from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView

from .forms import PostForm
from .models import Post


class DashboardView(LoginRequiredMixin, ListView):
    model = Post
    template_name = "posts/dashboard.html"
    context_object_name = "posts"

    def get_queryset(self):
        return Post.objects.filter(user=self.request.user)


class PostCreateView(LoginRequiredMixin, CreateView):
    model = Post
    form_class = PostForm
    template_name = "posts/post_form.html"

    def form_valid(self, form):
        form.instance.user = self.request.user
        messages.success(self.request, "Post created successfully.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("posts:detail", kwargs={"pk": self.object.pk})


class PostDetailView(LoginRequiredMixin, DetailView):
    model = Post
    template_name = "posts/post_detail.html"
    context_object_name = "post"

    def get_queryset(self):
        return Post.objects.filter(user=self.request.user)


class PostCancelView(LoginRequiredMixin, View):
    def post(self, request, pk):
        post = get_object_or_404(Post, pk=pk, user=request.user)
        if post.shared_at_linkedin:
            messages.error(
                request, "This post is already shared and cannot be cancelled."
            )
        elif post.cancelled_at:
            messages.info(request, "This post is already cancelled.")
        else:
            now = timezone.now()
            Post.objects.filter(pk=post.pk).update(
                cancelled_at=now, updated_at=now
            )
            messages.success(request, "Post cancelled.")
        return redirect("posts:detail", pk=post.pk)
