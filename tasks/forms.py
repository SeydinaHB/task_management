from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import Comment, Membership, Task, TaskList


class TaskListForm(forms.ModelForm):
    class Meta:
        model = TaskList
        fields = ["name", "description"]


class TaskForm(forms.ModelForm):
    due_at = forms.DateTimeField(
        label="Échéance",
        required=False,
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
        ),
    )

    class Meta:
        model = Task
        fields = ["title", "description", "assignee", "due_at"]

    def __init__(self, *args, task_list=None, **kwargs):
        super().__init__(*args, **kwargs)
        User = get_user_model()
        self.fields["assignee"].queryset = User.objects.filter(
            memberships__task_list=task_list
        )
        self.fields["assignee"].required = False
        self.fields["assignee"].empty_label = "Non attribuée"


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["body"]
        labels = {"body": "Votre commentaire"}
        widgets = {"body": forms.Textarea(attrs={"rows": 3})}


class InviteMemberForm(forms.Form):
    identifier = forms.CharField(
        label="Nom d'utilisateur ou e-mail", max_length=254
    )

    def __init__(self, *args, task_list=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.task_list = task_list
        self.user = None

    def clean_identifier(self):
        identifier = self.cleaned_data["identifier"].strip()
        User = get_user_model()
        user = (
            User.objects.filter(username__iexact=identifier).first()
            or User.objects.filter(email__iexact=identifier).first()
        )
        if user is None:
            raise forms.ValidationError("Aucun utilisateur trouvé.")
        if Membership.objects.filter(
            task_list=self.task_list, user=user
        ).exists():
            raise forms.ValidationError("Cet utilisateur est déjà membre.")
        self.user = user
        return identifier


class SignupForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "first_name", "last_name", "email")
        labels = {
            "first_name": "Prénom",
            "last_name": "Nom",
            "email": "Adresse e-mail",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("first_name", "last_name", "email"):
            self.fields[name].required = True

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        User = get_user_model()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Un compte existe déjà avec cette adresse e-mail."
            )
        return email