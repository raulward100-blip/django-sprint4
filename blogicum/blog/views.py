from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserChangeForm
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import HttpResponseNotFound
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import CommentForm, PostForm
from .models import Category, Comment, Post


POSTS_PER_PAGE = 10


def get_published_posts(posts=None):
    if posts is None:
        posts = Post.objects.all()

    return (
        posts.filter(
            is_published=True,
            pub_date__lte=timezone.now(),
            category__is_published=True,
        )
        .annotate(comment_count=Count('comments'))
        .select_related('author', 'category', 'location')
    )


def index(request):
    posts = get_published_posts().order_by('-pub_date')
    page_obj = Paginator(posts, POSTS_PER_PAGE).get_page(
        request.GET.get('page')
    )

    return render(
        request,
        'blog/index.html',
        {'page_obj': page_obj},
    )


def post_detail(request, post_id):
    post = get_object_or_404(Post, pk=post_id)

    is_visible = (
        post.is_published
        and post.pub_date <= timezone.now()
        and post.category is not None
        and post.category.is_published
    )
    if not is_visible and request.user != post.author:
        return HttpResponseNotFound()

    comments = post.comments.select_related('author').order_by('created_at')

    return render(
        request,
        'blog/detail.html',
        {
            'post': post,
            'comments': comments,
            'form': CommentForm(),
        },
    )


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category,
        slug=category_slug,
        is_published=True,
    )
    posts = get_published_posts(
        category.posts.all()
    ).order_by('-pub_date')
    page_obj = Paginator(posts, POSTS_PER_PAGE).get_page(
        request.GET.get('page')
    )

    return render(
        request,
        'blog/category.html',
        {
            'category': category,
            'page_obj': page_obj,
        },
    )


def profile(request, username):
    profile_user = get_object_or_404(
        get_user_model(),
        username=username,
    )
    posts = Post.objects.filter(author=profile_user)

    if request.user != profile_user:
        posts = get_published_posts(posts)

    posts = (
        posts.annotate(comment_count=Count('comments'))
        .select_related('author', 'category', 'location')
        .order_by('-pub_date')
    )
    page_obj = Paginator(posts, POSTS_PER_PAGE).get_page(
        request.GET.get('page')
    )

    return render(
        request,
        'blog/profile.html',
        {
            'profile': profile_user,
            'page_obj': page_obj,
        },
    )


@login_required
def create_post(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            return redirect(
                'blog:profile',
                username=request.user.username,
            )
    else:
        form = PostForm()

    return render(
        request,
        'blog/create.html',
        {'form': form},
    )


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)

    if post.author != request.user:
        return redirect(
            'blog:post_detail',
            post_id=post.pk,
        )

    if request.method == 'POST':
        form = PostForm(
            request.POST,
            request.FILES,
            instance=post,
        )
        if form.is_valid():
            form.save()
            return redirect(
                'blog:post_detail',
                post_id=post.pk,
            )
    else:
        form = PostForm(instance=post)

    return render(
        request,
        'blog/create.html',
        {'form': form},
    )


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author != request.user:
        return HttpResponseNotFound()

    form = PostForm(instance=post)

    if request.method == 'POST':
        post.delete()
        return redirect(
            'blog:profile',
            username=request.user.username,
        )

    return render(
        request,
        'blog/create.html',
        {'form': form},
    )


@login_required
def add_comment(request, post_id):
    post = get_object_or_404(Post, pk=post_id)

    if request.method == 'POST':
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            comment.author = request.user
            comment.save()

    return redirect(
        'blog:post_detail',
        post_id=post.pk,
    )


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post_id=post_id,
    )
    if comment.author != request.user:
        return HttpResponseNotFound()

    if request.method == 'POST':
        form = CommentForm(
            request.POST,
            instance=comment,
        )
        if form.is_valid():
            form.save()
            return redirect(
                f'/posts/{post_id}/#comment_{comment_id}'
            )
    else:
        form = CommentForm(instance=comment)

    return render(
        request,
        'blog/create.html',
        {'form': form},
    )


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post_id=post_id,
    )

    if comment.author != request.user:
        return HttpResponseNotFound()

    if request.method == 'POST':
        comment.delete()
        return redirect(
            'blog:post_detail',
            post_id=post_id,
        )

    return render(
        request,
        'blog/create.html',
        {'comment': comment},
    )


@login_required
def edit_profile(request):
    form = UserChangeForm(
        request.POST or None,
        instance=request.user,
    )

    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect(
            'blog:profile',
            username=request.user.username,
        )

    return render(
        request,
        'blog/create.html',
        {'form': form},
    )
