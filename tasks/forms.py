from django import forms
from django.contrib.auth import get_user_model

from .models import Comment, Task, TaskList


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