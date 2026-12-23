from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Comment, Membership, Task, TaskList

User = get_user_model()


class BaseTestCase(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", password="pass12345")
        self.member = User.objects.create_user("member", password="pass12345")
        self.outsider = User.objects.create_user("outsider", password="pass12345")
        self.task_list = TaskList.objects.create(name="Projet", owner=self.owner)
        Membership.objects.create(task_list=self.task_list, user=self.owner)
        Membership.objects.create(task_list=self.task_list, user=self.member)
        self.task = Task.objects.create(
            task_list=self.task_list, title="T1", created_by=self.owner
        )

    def login(self, user):
        self.client.login(username=user.username, password="pass12345")


class AccessTests(BaseTestCase):
    def test_anonymous_is_redirected_to_login(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/connexion/", response["Location"])

    def test_outsider_gets_404_everywhere(self):
        self.login(self.outsider)
        urls = [
            reverse("list_detail", args=[self.task_list.pk]),
            reverse("task_create", args=[self.task_list.pk]),
            reverse("task_detail", args=[self.task.pk]),
            reverse("task_edit", args=[self.task.pk]),
        ]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_dashboard_shows_only_own_lists(self):
        other = TaskList.objects.create(name="Secrète", owner=self.outsider)
        Membership.objects.create(task_list=other, user=self.outsider)
        self.login(self.member)
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "Projet")
        self.assertNotContains(response, "Secrète")


class ListTests(BaseTestCase):
    def test_creator_becomes_owner_and_member(self):
        self.login(self.member)
        self.client.post(reverse("list_create"), {"name": "Nouvelle"})
        task_list = TaskList.objects.get(name="Nouvelle")
        self.assertEqual(task_list.owner, self.member)
        self.assertTrue(
            Membership.objects.filter(task_list=task_list, user=self.member).exists()
        )

    def test_list_name_is_required(self):
        self.login(self.owner)
        self.client.post(reverse("list_create"), {"name": ""})
        self.assertEqual(TaskList.objects.count(), 1)

    def test_only_owner_can_edit_list(self):
        self.login(self.member)
        url = reverse("list_edit", args=[self.task_list.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.post(url, {"name": "Piraté"})
        self.task_list.refresh_from_db()
        self.assertEqual(self.task_list.name, "Projet")

    def test_delete_needs_post_and_removes_everything(self):
        Comment.objects.create(task=self.task, author=self.owner, body="Salut")
        self.login(self.owner)
        url = reverse("list_delete", args=[self.task_list.pk])
        self.client.get(url)
        self.assertTrue(TaskList.objects.filter(pk=self.task_list.pk).exists())
        self.client.post(url)
        self.assertFalse(TaskList.objects.filter(pk=self.task_list.pk).exists())
        self.assertEqual(Task.objects.count(), 0)
        self.assertEqual(Comment.objects.count(), 0)
        self.assertEqual(Membership.objects.count(), 0)

    def test_member_cannot_delete_list(self):
        self.login(self.member)
        url = reverse("list_delete", args=[self.task_list.pk])
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(TaskList.objects.filter(pk=self.task_list.pk).exists())


class TaskTests(BaseTestCase):
    def test_cannot_assign_to_non_member(self):
        self.login(self.owner)
        self.client.post(
            reverse("task_create", args=[self.task_list.pk]),
            {"title": "T2", "assignee": self.outsider.pk},
        )
        self.assertFalse(Task.objects.filter(title="T2").exists())

    def test_can_assign_to_member(self):
        self.login(self.owner)
        self.client.post(
            reverse("task_create", args=[self.task_list.pk]),
            {"title": "T2", "assignee": self.member.pk},
        )
        task = Task.objects.get(title="T2")
        self.assertEqual(task.assignee, self.member)
        self.assertEqual(task.created_by, self.owner)

    def test_task_title_is_required(self):
        self.login(self.owner)
        self.client.post(reverse("task_create", args=[self.task_list.pk]), {"title": ""})
        self.assertEqual(Task.objects.count(), 1)

    def test_status_change_sets_and_clears_completed_at(self):
        self.login(self.member)
        url = reverse("task_detail", args=[self.task.pk])
        self.client.post(url, {"status": "done"})
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "done")
        self.assertIsNotNone(self.task.completed_at)
        self.client.post(url, {"status": "todo"})
        self.task.refresh_from_db()
        self.assertIsNone(self.task.completed_at)

    def test_invalid_status_is_ignored(self):
        self.login(self.member)
        self.client.post(reverse("task_detail", args=[self.task.pk]), {"status": "nimporte"})
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "todo")


class CommentTests(BaseTestCase):
    def test_empty_comment_is_rejected(self):
        self.login(self.member)
        self.client.post(reverse("task_detail", args=[self.task.pk]), {"body": "   "})
        self.assertEqual(Comment.objects.count(), 0)

    def test_member_can_comment(self):
        self.login(self.member)
        self.client.post(reverse("task_detail", args=[self.task.pk]), {"body": "Bonjour"})
        comment = Comment.objects.get()
        self.assertEqual(comment.author, self.member)

    def test_comment_html_is_escaped(self):
        Comment.objects.create(task=self.task, author=self.owner, body="<script>x</script>")
        self.login(self.owner)
        response = self.client.get(reverse("task_detail", args=[self.task.pk]))
        self.assertNotContains(response, "<script>x</script>")


class MemberTests(BaseTestCase):
    def test_owner_can_invite_once(self):
        self.login(self.owner)
        url = reverse("list_detail", args=[self.task_list.pk])
        self.client.post(url, {"identifier": "outsider"})
        self.assertTrue(
            Membership.objects.filter(task_list=self.task_list, user=self.outsider).exists()
        )
        self.client.post(url, {"identifier": "outsider"})
        self.assertEqual(
            Membership.objects.filter(task_list=self.task_list, user=self.outsider).count(), 1
        )

    def test_unknown_user_is_rejected(self):
        self.login(self.owner)
        self.client.post(
            reverse("list_detail", args=[self.task_list.pk]), {"identifier": "fantome"}
        )
        self.assertEqual(Membership.objects.count(), 2)

    def test_member_cannot_invite(self):
        self.login(self.member)
        self.client.post(
            reverse("list_detail", args=[self.task_list.pk]), {"identifier": "outsider"}
        )
        self.assertFalse(
            Membership.objects.filter(task_list=self.task_list, user=self.outsider).exists()
        )

    def test_remove_member_unassigns_tasks_and_keeps_comments(self):
        self.task.assignee = self.member
        self.task.save()
        Comment.objects.create(task=self.task, author=self.member, body="Reste")
        self.login(self.owner)
        url = reverse("member_remove", args=[self.task_list.pk, self.member.pk])
        self.client.post(url)
        self.assertFalse(
            Membership.objects.filter(task_list=self.task_list, user=self.member).exists()
        )
        self.task.refresh_from_db()
        self.assertIsNone(self.task.assignee)
        self.assertEqual(Comment.objects.count(), 1)

    def test_owner_cannot_be_removed(self):
        self.login(self.owner)
        url = reverse("member_remove", args=[self.task_list.pk, self.owner.pk])
        self.client.post(url)
        self.assertTrue(
            Membership.objects.filter(task_list=self.task_list, user=self.owner).exists()
        )

    def test_member_cannot_remove_others(self):
        self.login(self.member)
        url = reverse("member_remove", args=[self.task_list.pk, self.owner.pk])
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_removed_member_loses_access(self):
        Membership.objects.filter(task_list=self.task_list, user=self.member).delete()
        self.login(self.member)
        response = self.client.get(reverse("list_detail", args=[self.task_list.pk]))
        self.assertEqual(response.status_code, 404)