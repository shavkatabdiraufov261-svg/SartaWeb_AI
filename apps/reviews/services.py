"""Sartaroshlarni baho bo'yicha tartiblash.

Oddiy o'rtacha baho adolatsiz: bitta 5 yulduzli yangi sartarosh 100 ta izohli 4.8 li sartaroshdan
yuqori chiqib qoladi. Shuning uchun "ehtiyotkor o'rtacha" ishlatiladi: har bir sartaroshga
PRIOR_WEIGHT ta xayoliy PRIOR_MEAN baho qo'shiladi. Izoh ko'payganda haqiqiy o'rtacha hal qiladi.
Bahosizlar o'rtada turadi, yomon baholilar ulardan pastga tushadi.
"""
from django.db.models import Avg, Count, ExpressionWrapper, F, FloatField, Sum, Value
from django.db.models.functions import Coalesce

PRIOR_MEAN = 3.5
PRIOR_WEIGHT = 3.0


def ranked(profiles):
    """Sartaroshlar ro'yxatini eng yaxshisidan boshlab tartiblab, `rating_avg` va `review_count` bilan qaytaradi."""
    qs = profiles.annotate(
        review_count=Count('reviews', distinct=True),
        rating_sum=Coalesce(Sum('reviews__rating'), 0),
    ).annotate(
        score=ExpressionWrapper(
            (Value(PRIOR_MEAN * PRIOR_WEIGHT) + F('rating_sum')) / (Value(PRIOR_WEIGHT) + F('review_count')),
            output_field=FloatField(),
        )
    ).order_by('-score', '-review_count', 'full_name')
    result = list(qs)
    for p in result:
        p.rating_avg = round(p.rating_sum / p.review_count, 1) if p.review_count else None
    return result


def review_context(shop, user):
    reviews = shop.reviews.select_related('author', 'author__profile')
    stats = reviews.aggregate(avg=Avg('rating'), n=Count('id'))
    return {
        'review_avg': round(stats['avg'], 1) if stats['avg'] else None,
        'review_count': stats['n'],
        'my_review': reviews.filter(author=user).first(),
        'review_list': reviews.exclude(author=user)[:50],
    }
