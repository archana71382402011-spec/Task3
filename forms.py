import re
from datetime import date

from django import forms

from . import store

DEPARTMENTS = [
    "Computer Science and Engineering", "Information Technology", "Artificial Intelligence and Data Science",
    "Electronics and Communication Engineering", "Electrical and Electronics Engineering",
    "Mechanical Engineering", "Civil Engineering",
]
YEARS = ["First Year", "Second Year", "Third Year", "Fourth Year"]


def choices(values):
    return [("", "Select")] + [(v, v) for v in values]


class BootstrapForm(forms.Form):
    def __init__(self, *args, key=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.key = key  # ID or code of the record being edited
        for field in self.fields.values():
            select = isinstance(field.widget, forms.Select)
            field.widget.attrs["class"] = "form-select" if select else "form-control"


class StudentForm(BootstrapForm):
    full_name = forms.CharField(max_length=100)
    roll_number = forms.CharField(max_length=30)
    date_of_birth = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    gender = forms.ChoiceField(choices=choices(["Female", "Male", "Other"]))
    email = forms.EmailField(label="Email Address")
    phone = forms.CharField(label="Phone Number", max_length=20)
    department = forms.ChoiceField(choices=choices(DEPARTMENTS))
    course = forms.ChoiceField()
    academic_year = forms.ChoiceField(choices=choices(YEARS))
    semester = forms.IntegerField(min_value=1, max_value=8)
    attendance = forms.FloatField(label="Attendance Percentage", min_value=0, max_value=100)
    address = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}), max_length=300)
    status = forms.ChoiceField(label="Student Status", choices=[("Active", "Active"), ("Inactive", "Inactive")])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.courses = {c["code"]: c for c in store.load("courses")["courses"]}
        self.fields["course"].choices = [("", "Select")] + [(k, c["name"]) for k, c in self.courses.items()]

    def clean_roll_number(self):
        roll = self.cleaned_data["roll_number"]
        for s in store.load("students")["students"]:
            if s["student_id"] != self.key and s["roll_number"].lower() == roll.lower():
                raise forms.ValidationError("This roll number is already registered.")
        return roll

    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        if not re.fullmatch(r"\+?[\d\s-]+", phone) or not 10 <= len(re.sub(r"\D", "", phone)) <= 15:
            raise forms.ValidationError("Enter 10 to 15 digits.")
        return phone

    def clean_date_of_birth(self):
        dob = self.cleaned_data["date_of_birth"]
        if not date(1901, 1, 1) <= dob < date.today():
            raise forms.ValidationError("Enter a valid past date.")
        return dob.isoformat()

    def clean(self):
        data = super().clean()
        year, semester = data.get("academic_year"), data.get("semester")
        if year and semester:
            last = (YEARS.index(year) + 1) * 2
            if semester not in (last - 1, last):
                self.add_error("semester", f"{year} has semester {last - 1} or {last}.")
        course = self.courses.get(data.get("course"))
        if course and data.get("department") and course["department"] != data["department"]:
            self.add_error("course", "This course belongs to a different department.")
        return data


class CourseForm(BootstrapForm):
    code = forms.RegexField(r"^[A-Za-z0-9-]{2,12}$", label="Course Code")
    name = forms.CharField(label="Course Name", max_length=120)
    department = forms.ChoiceField(choices=choices(DEPARTMENTS))
    duration = forms.IntegerField(label="Duration (years)", min_value=1, max_value=6)
    description = forms.CharField(required=False, max_length=300, widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.key:
            self.fields["code"].disabled = True  # students refer to the code

    def clean_code(self):
        code = self.cleaned_data["code"].upper()
        if not self.key and any(c["code"] == code for c in store.load("courses")["courses"]):
            raise forms.ValidationError("This course code already exists.")
        return code
