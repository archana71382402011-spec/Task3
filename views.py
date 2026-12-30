import json
import re
from functools import wraps

from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from . import store
from .forms import DEPARTMENTS, YEARS, CourseForm, StudentForm


def safe(view):
    """Show file problems as a readable message instead of crashing."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        try:
            with store.LOCK:
                return view(request, *args, **kwargs)
        except (store.DataError, OSError) as error:
            return HttpResponse(f"Data file problem. {error}", status=500, content_type="text/plain")
    return wrapper


def find(items, field, key):
    for item in items:
        if item[field] == key:
            return item
    raise Http404("Record not found")


def page(request, name):
    return render(request, f"{name}.html")


@safe
def home(request):
    students = store.load("students")["students"]
    average = sum(float(s["attendance"]) for s in students) / (len(students) or 1)
    return render(request, "index.html", {
        "total": len(students),
        "active": sum(s["status"] == "Active" for s in students),
        "departments": len({s["department"] for s in students}),
        "average": f"{average:.1f}%",
    })


@safe
def student_form(request, key=None):
    data = store.load("students")
    current = find(data["students"], "student_id", key) if key else None
    form = StudentForm(request.POST or None, initial=current, key=key)
    if request.method == "POST" and form.is_valid():
        record = {"student_id": key or store.next_id(data), **form.cleaned_data}
        if current:
            current.update(record)
        else:
            data["students"].append(record)
            data["last_id"] = int(record["student_id"][3:])
        store.save("students", data)
        messages.success(request, "Student updated." if key else "Student saved.")
        return redirect("records" if key else "add_student")
    return render(request, "add_student.html", {"form": form, "student_id": key or store.next_id(data)})


@safe
def records(request):
    students = store.load("students")["students"]
    q = request.GET
    text = q.get("search", "").strip().lower()
    fields = ("full_name", "student_id", "roll_number", "department", "email")
    found = [
        s for s in students
        if any(text in s[f].lower() for f in fields)
        and all(not q.get(f) or s[f] == q[f] for f in ("department", "academic_year", "status"))
    ]
    if q.get("sort") == "name":
        found.sort(key=lambda s: s["full_name"].lower())
    elif q.get("sort") == "attendance":
        found.sort(key=lambda s: float(s["attendance"]), reverse=True)
    else:
        found.reverse()
    return render(request, "student_records.html", {
        "students": found, "total": len(students), "q": q, "departments": DEPARTMENTS, "years": YEARS,
    })


@safe
@require_POST
def delete_student(request, key):
    data = store.load("students")
    student = find(data["students"], "student_id", key)
    data["last_id"] = int(store.next_id(data)[3:]) - 1  # never reuse an ID
    data["students"].remove(student)
    store.save("students", data)
    messages.success(request, "Student deleted.")
    return redirect("records")


@safe
def export_json(request):
    body = json.dumps({"students": store.load("students")["students"]}, indent=2, ensure_ascii=False)
    response = HttpResponse(body, content_type="application/json")
    response["Content-Disposition"] = 'attachment; filename="students.json"'
    return response


@safe
@require_POST
def import_json(request):
    data = store.load("students")
    added = skipped = 0
    try:
        incoming = json.loads(request.FILES["file"].read().decode("utf-8-sig"))["students"]
        for number, raw in enumerate(incoming, 1):
            key = str(raw.get("student_id", ""))
            if not re.fullmatch(r"STU\d{3,}", key):
                raise ValueError(f"Record {number}: invalid student ID.")
            if any(s["student_id"] == key or s["roll_number"].lower() == str(raw.get("roll_number", "")).strip().lower()
                   for s in data["students"]):
                skipped += 1
                continue
            form = StudentForm(raw, key=key)
            form.fields["course"].required = False  # older records have no course
            if not form.is_valid():
                field, errors = next(iter(form.errors.items()))
                raise ValueError(f"Record {number}, {field}: {errors[0]}")
            data["students"].append({"student_id": key, **form.cleaned_data})
            added += 1
    except (KeyError, ValueError, TypeError, AttributeError) as error:
        messages.error(request, f"Import failed, nothing was changed. {error}")
    else:
        store.save("students", data)
        messages.success(request, f"Imported {added}. Skipped {skipped} duplicates.")
    return redirect("records")


@safe
def courses(request, key=None):
    data = store.load("courses")
    current = find(data["courses"], "code", key) if key else None
    form = CourseForm(request.POST or None, initial=current, key=key)
    if request.method == "POST" and form.is_valid():
        if current:
            moved = current["department"] != form.cleaned_data["department"]
            if moved and any(s.get("course") == key for s in store.load("students")["students"]):
                form.add_error("department", "Students are enrolled, so the department cannot change.")
            else:
                current.update(form.cleaned_data)
        else:
            data["courses"].append(form.cleaned_data)
        if not form.errors:
            store.save("courses", data)
            messages.success(request, "Course saved.")
            return redirect("courses")
    return render(request, "course.html", {"form": form, "courses": data["courses"], "editing": key})


@safe
@require_POST
def delete_course(request, key):
    data = store.load("courses")
    course = find(data["courses"], "code", key)
    if any(s.get("course") == key for s in store.load("students")["students"]):
        messages.error(request, "This course has enrolled students. Move them to another course first.")
    else:
        data["courses"].remove(course)
        store.save("courses", data)
        messages.success(request, "Course deleted.")
    return redirect("courses")
