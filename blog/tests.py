from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Category, Comment, Post

User = get_user_model()


class BlogTests(TestCase):
    """Tests for public blog pages, comments, auth, and author permissions."""

    def setUp(self):
        self.author = User.objects.create_user(
            username="writer",
            email="writer@example.com",
            password="StrongPassword123!",
        )
        self.other_user = User.objects.create_user(
            username="reader",
            email="reader@example.com",
            password="StrongPassword123!",
        )
        self.category = Category.objects.create(name="Technology")
        self.published_post = Post.objects.create(
            title="Published Django Article",
            slug="published-django-article",
            body="This article covers Django templates and views.",
            author=self.author,
            category=self.category,
            is_published=True,
        )
        self.draft_post = Post.objects.create(
            title="Secret Draft Article",
            slug="secret-draft-article",
            body="This draft is not ready yet.",
            author=self.author,
            category=self.category,
            is_published=False,
        )

    def test_home_page_shows_published_post(self):
        response = self.client.get(reverse("blog:post_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.published_post.title)

    def test_draft_is_hidden_and_detail_returns_404(self):
        list_response = self.client.get(reverse("blog:post_list"))
        self.assertNotContains(list_response, self.draft_post.title)

        detail_response = self.client.get(
            reverse("blog:post_detail", kwargs={"slug": self.draft_post.slug})
        )
        self.assertEqual(detail_response.status_code, 404)

    def test_post_detail_returns_200(self):
        response = self.client.get(
            reverse("blog:post_detail", kwargs={"slug": self.published_post.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.published_post.title)

    def test_posting_valid_comment_saves_and_redirects(self):
        url = reverse("blog:post_detail", kwargs={"slug": self.published_post.slug})
        response = self.client.post(
            url,
            {
                "name": "Alice",
                "email": "alice@example.com",
                "message": "Very helpful explanation!",
            },
        )
        self.assertRedirects(response, url)
        self.assertTrue(
            Comment.objects.filter(
                post=self.published_post,
                name="Alice",
                message="Very helpful explanation!",
            ).exists()
        )

    def test_search_returns_only_matching_post(self):
        other_post = Post.objects.create(
            title="Python Basics Guide",
            slug="python-basics-guide",
            body="Learn lists, loops, and functions.",
            author=self.author,
            category=self.category,
            is_published=True,
        )
        response = self.client.get(reverse("blog:post_list"), {"q": "templates"})
        self.assertContains(response, self.published_post.title)
        self.assertNotContains(response, other_post.title)

    def test_create_post_requires_login(self):
        create_url = reverse("blog:post_create")
        response = self.client.get(create_url)
        self.assertRedirects(response, f"{reverse('blog:login')}?next={create_url}")

    def test_logged_in_user_can_create_post_and_becomes_author(self):
        self.client.force_login(self.author)
        response = self.client.post(
            reverse("blog:post_create"),
            {
                "title": "New Student Post",
                "slug": "new-student-post",
                "body": "Written by the signed-in author.",
                "category": self.category.pk,
                "is_published": True,
            },
        )
        created_post = Post.objects.get(slug="new-student-post")
        self.assertEqual(created_post.author, self.author)
        self.assertRedirects(response, created_post.get_absolute_url())

    def test_user_cannot_edit_or_delete_another_users_post(self):
        self.client.force_login(self.other_user)
        edit_url = reverse("blog:post_update", kwargs={"slug": self.published_post.slug})
        delete_url = reverse("blog:post_delete", kwargs={"slug": self.published_post.slug})

        self.assertEqual(self.client.get(edit_url).status_code, 404)
        self.assertEqual(
            self.client.post(
                edit_url,
                {
                    "title": "Hacked Title",
                    "slug": self.published_post.slug,
                    "body": "Hacked body",
                    "is_published": True,
                },
            ).status_code,
            404,
        )
        self.assertEqual(self.client.get(delete_url).status_code, 404)
        self.assertEqual(self.client.post(delete_url).status_code, 404)

        self.published_post.refresh_from_db()
        self.assertEqual(self.published_post.title, "Published Django Article")

    def test_author_can_delete_own_post(self):
        self.client.force_login(self.author)
        delete_url = reverse("blog:post_delete", kwargs={"slug": self.published_post.slug})
        response = self.client.post(delete_url)
        self.assertRedirects(response, reverse("blog:post_list"))
        self.assertFalse(Post.objects.filter(pk=self.published_post.pk).exists())

    def test_signup_creates_user_and_logs_in(self):
        response = self.client.post(
            reverse("blog:signup"),
            {
                "username": "newstudent",
                "email": "newstudent@example.com",
                "password1": "StrongPass#2026",
                "password2": "StrongPass#2026",
            },
        )
        self.assertRedirects(response, reverse("blog:post_list"))
        new_user = User.objects.get(username="newstudent")
        self.assertEqual(int(self.client.session["_auth_user_id"]), new_user.pk)

    def test_my_posts_requires_login(self):
        my_posts_url = reverse("blog:my_posts")
        response = self.client.get(my_posts_url)
        self.assertRedirects(response, f"{reverse('blog:login')}?next={my_posts_url}")

    def test_my_posts_lists_authors_published_and_drafts_only(self):
        other_post = Post.objects.create(
            title="Another Author Post",
            slug="another-author-post",
            body="Written by someone else.",
            author=self.other_user,
            category=self.category,
            is_published=True,
        )
        self.client.force_login(self.author)
        response = self.client.get(reverse("blog:my_posts"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.published_post.title)
        self.assertContains(response, self.draft_post.title)
        self.assertContains(
            response, reverse("blog:post_update", kwargs={"slug": self.draft_post.slug})
        )
        self.assertContains(
            response, reverse("blog:post_delete", kwargs={"slug": self.draft_post.slug})
        )
        self.assertNotContains(response, other_post.title)
