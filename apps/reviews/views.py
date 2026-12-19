from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from datetime import timedelta

from apps.accounts.models import Profile
from apps.accounts.roles import client_required

from .models import BarberReview, SiteComment


@client_required
@require_POST
def submit_review(request, shop_id):
    shop = get_object_or_404(Profile, pk=shop_id, role=Profile.ROLE_BARBER)
    try:
        rating = int(request.POST.get('rating', ''))
    except ValueError:
        rating = 0
    text = request.POST.get('text', '').strip()[:600]
    if rating not in (1, 2, 3, 4, 5):
        messages.error(request, 'Iltimos, yulduzcha tanlang (1 dan 5 gacha).')
    else:
        BarberReview.objects.update_or_create(
            barber=shop, author=request.user, defaults={'rating': rating, 'text': text})
        messages.success(request, 'Bahoyingiz saqlandi. Rahmat!')
    return redirect(reverse('shop_detail', args=[shop.pk]) + '#reviews')


@client_required
@require_POST
def delete_review(request, pk):
    review = get_object_or_404(BarberReview, pk=pk, author=request.user)
    shop_id = review.barber_id
    review.delete()
    messages.success(request, 'Bahoyingiz o‘chirildi.')
    return redirect(reverse('shop_detail', args=[shop_id]) + '#reviews')


@login_required
def site_comments(request):
    if request.method == 'POST':
        text = request.POST.get('text', '').strip()
        recent = SiteComment.objects.filter(user=request.user, created_at__gte=timezone.now() - timedelta(seconds=30))
        if not text:
            messages.error(request, 'Izoh matnini yozing.')
        elif len(text) > 500:
            messages.error(request, 'Izoh 500 belgidan oshmasin.')
        elif recent.exists():
            messages.error(request, 'Iltimos, bir oz kutib, keyin yana yozing.')
        else:
            SiteComment.objects.create(user=request.user, text=text)
            messages.success(request, 'Izohingiz qo‘shildi. Rahmat!')
        return redirect('site_comments')

    profile = Profile.objects.filter(user=request.user).first()
    my_reviews = []
    if profile and profile.is_barber:
        my_reviews = profile.reviews.select_related('author', 'author__profile')
    return render(request, 'reviews/site_comments.html', {
        'comments': SiteComment.objects.select_related('user', 'user__profile')[:100],
        'my_reviews': my_reviews,
        'profile': profile,
    })


@login_required
@require_POST
def delete_site_comment(request, pk):
    comment = get_object_or_404(SiteComment, pk=pk)
    if comment.user_id == request.user.id or request.user.is_staff:
        comment.delete()
        messages.success(request, 'Izoh o‘chirildi.')
    return redirect('site_comments')
