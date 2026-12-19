from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.orders.models import Debt, Order


class Command(BaseCommand):
    help = (
        "Egasi yo'q zakazlarni va bir xil email bilan ochilgan boshqa hisoblardagi zakaz/qarzlarni "
        "berilgan email egasiga o'tkazadi. Avval ko'rib chiqish (hech narsa o'zgarmaydi), "
        "keyin --apply bilan bajariladi."
    )

    def add_arguments(self, parser):
        parser.add_argument('email')
        parser.add_argument('--apply', action='store_true', help="O'zgarishlarni haqiqatan bajarish")

    def handle(self, *args, email, apply, **opts):
        User = get_user_model()
        target = User.objects.filter(email__iexact=email).order_by('id').first()
        if not target:
            raise CommandError(f"{email} emailli foydalanuvchi topilmadi.")
        same_email = User.objects.filter(email__iexact=email).exclude(pk=target.pk)

        orphan_orders = Order.objects.filter(owner__isnull=True)
        dup_orders = Order.objects.filter(owner__in=same_email)
        dup_debts = Debt.objects.filter(owner__in=same_email)

        self.stdout.write(f"Egasi: {target.username} ({target.email})")
        self.stdout.write(f"  egasiz zakazlar: {orphan_orders.count()}")
        self.stdout.write(f"  shu emailli boshqa hisoblardagi zakazlar: {dup_orders.count()}")
        self.stdout.write(f"  shu emailli boshqa hisoblardagi qarzlar: {dup_debts.count()}")

        if not apply:
            self.stdout.write(self.style.WARNING("Hech narsa o'zgartirilmadi. Bajarish uchun --apply qo'shing."))
            return
        orphan_orders.update(owner=target)
        dup_orders.update(owner=target)
        dup_debts.update(owner=target)
        self.stdout.write(self.style.SUCCESS("Tayyor: ma'lumotlar o'tkazildi."))
