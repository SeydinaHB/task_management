from django import forms
from django.contrib.auth import get_user_model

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