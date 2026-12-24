from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Count, Q , F
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CommentForm, InviteMemberForm, TaskForm, TaskListForm
from .models import Membership, Task, TaskList


def _user_lists(user):
    return TaskList.objects.filter(
        pk__in=Membership.objects.filter(user=user).values("task_list")
    ).annotate(
        member_count=Count("memberships", distinct=True),
        task_total=Count("tasks", distinct=True),
        task_done=Count(
            "tasks",
            filter=Q(tasks__status=Task.Status.DONE),
            distinct=True,
        ),
    )


def _user_tasks(user):
    return (
        Task.objects.filter(assignee=user)
        .select_related("task_list")
        .order_by(F("due_at").asc(nulls_last=True), "-created_at")
    )


@login_required
def dashboard(request):
    lists = _user_lists(request.user)
    my_tasks = _user_tasks(request.user)
    open_tasks = my_tasks.exclude(status=Task.Status.DONE)
    return render(
        request,
        "tasks/dashboard.html",
        {
            "list_count": lists.count(),
            "recent_lists": lists[:3],
            "open_count": open_tasks.count(),
            "done_count": my_tasks.filter(status=Task.Status.DONE).count(),
            "upcoming_tasks": open_tasks[:5],
        },
    )


@login_required
def list_index(request):
    return render(
        request,
        "tasks/list_index.html",
        {"task_lists": _user_lists(request.user)},
    )


@login_required
def my_tasks(request):
    tasks = _user_tasks(request.user)
    status = request.GET.get("status", "")
    if status in Task.Status.values:
        tasks = tasks.filter(status=status)
    else:
        status = ""
    return render(
        request,
        "tasks/my_tasks.html",
        {
            "tasks": tasks,
            "statuses": Task.Status.choices,
            "current_status": status,
        },
    )


@login_required
def list_create(request):
    form = TaskListForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        task_list = form.save(commit=False)
        task_list.owner = request.user
        task_list.save()
        Membership.objects.create(task_list=task_list, user=request.user)
        return redirect("dashboard")
    return render(request, "tasks/list_form.html", {"form": form})


def signup(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("dashboard")
    return render(request, "registration/signup.html", {"form": form})


@login_required
def list_detail(request, pk):
    task_list = get_object_or_404(
        TaskList, pk=pk, memberships__user=request.user
    )
    is_owner = task_list.owner == request.user
    invite_form = None
    if is_owner:
        invite_form = InviteMemberForm(
            request.POST or None, task_list=task_list
        )
        if request.method == "POST" and invite_form.is_valid():
            Membership.objects.create(
                task_list=task_list, user=invite_form.user
            )
            return redirect("list_detail", pk=task_list.pk)
    tasks = task_list.tasks.select_related("assignee")
    total = tasks.count()
    done = tasks.filter(status=Task.Status.DONE).count()
    members = task_list.memberships.select_related("user")
    return render(
        request,
        "tasks/list_detail.html",
        {
            "task_list": task_list,
            "tasks": tasks,
            "members": members,
            "total": total,
            "done": done,
            "is_owner": is_owner,
            "invite_form": invite_form,
        },
    )


@login_required
def list_edit(request, pk):
    task_list = get_object_or_404(TaskList, pk=pk, owner=request.user)
    form = TaskListForm(request.POST or None, instance=task_list)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("list_detail", pk=task_list.pk)
    return render(
        request,
        "tasks/list_form.html",
        {"form": form, "task_list": task_list, "editing": True},
    )


@login_required
def list_delete(request, pk):
    task_list = get_object_or_404(TaskList, pk=pk, owner=request.user)
    if request.method == "POST":
        task_list.delete()
        return redirect("dashboard")
    return render(
        request,
        "tasks/list_confirm_delete.html",
        {
            "task_list": task_list,
            "task_count": task_list.tasks.count(),
            "member_count": task_list.memberships.count(),
        },
    )


@login_required
def task_create(request, pk):
    task_list = get_object_or_404(
        TaskList, pk=pk, memberships__user=request.user
    )
    form = TaskForm(request.POST or None, task_list=task_list)
    if request.method == "POST" and form.is_valid():
        task = form.save(commit=False)
        task.task_list = task_list
        task.created_by = request.user
        task.save()
        return redirect("list_detail", pk=task_list.pk)
    return render(
        request,
        "tasks/task_form.html",
        {"form": form, "task_list": task_list},
    )


@login_required
def task_detail(request, pk):
    task = get_object_or_404(
        Task.objects.select_related("task_list", "assignee"),
        pk=pk,
        task_list__memberships__user=request.user,
    )
    comment_form = CommentForm()
    if request.method == "POST":
        if "status" in request.POST:
            status = request.POST.get("status")
            if status in Task.Status.values:
                task.status = status
                task.save()
            return redirect("task_detail", pk=task.pk)
        comment_form = CommentForm(request.POST)
        if comment_form.is_valid():
            comment = comment_form.save(commit=False)
            comment.task = task
            comment.author = request.user
            comment.save()
            return redirect("task_detail", pk=task.pk)
    return render(
        request,
        "tasks/task_detail.html",
        {
            "task": task,
            "statuses": Task.Status.choices,
            "comments": task.comments.select_related("author"),
            "comment_form": comment_form,
        },
    )


@login_required
def task_edit(request, pk):
    task = get_object_or_404(
        Task.objects.select_related("task_list"),
        pk=pk,
        task_list__memberships__user=request.user,
    )
    form = TaskForm(
        request.POST or None, instance=task, task_list=task.task_list
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("task_detail", pk=task.pk)
    return render(
        request,
        "tasks/task_form.html",
        {
            "form": form,
            "task_list": task.task_list,
            "task": task,
            "editing": True,
        },
    )


@login_required
def member_remove(request, pk, user_id):
    task_list = get_object_or_404(TaskList, pk=pk, owner=request.user)
    membership = get_object_or_404(
        Membership.objects.select_related("user"),
        task_list=task_list,
        user_id=user_id,
    )
    if membership.user == task_list.owner:
        return redirect("list_detail", pk=task_list.pk)
    assigned_count = Task.objects.filter(
        task_list=task_list, assignee=membership.user
    ).count()
    if request.method == "POST":
        Task.objects.filter(
            task_list=task_list, assignee=membership.user
        ).update(assignee=None)
        membership.delete()
        return redirect("list_detail", pk=task_list.pk)
    return render(
        request,
        "tasks/member_confirm_remove.html",
        {
            "task_list": task_list,
            "member": membership.user,
            "assigned_count": assigned_count,
        },
    )