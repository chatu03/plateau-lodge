from django.core.management.base import BaseCommand
from desk.service import expire


class Command(BaseCommand):
    help = "Release overdue pending holds"

    def handle(self, *args, **kwargs):
        expire()
