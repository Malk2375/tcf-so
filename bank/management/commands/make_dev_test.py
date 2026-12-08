from django.core.management.base import BaseCommand, CommandError

from bank.demo import require_demo
from bank.devtest import make_dev_draft, make_dev_test
from bank.models import ExamFormat, Test


class Command(BaseCommand):
    help = (
        "Crée un test factice (développement uniquement) : publié avec audio, ou brouillon importé."
    )

    def add_arguments(self, parser):
        parser.add_argument("--mode", choices=["rapide", "moyen", "reel"], default="rapide")
        parser.add_argument(
            "--draft",
            action="store_true",
            help="Passe par le brief et l'import : test en brouillon, sans audio, à relire.",
        )
        parser.add_argument(
            "--total",
            type=int,
            help="Crée des tests publiés jusqu'à en avoir ce nombre dans le mode (8.1 bis).",
        )

    def handle(self, *args, mode, draft, total=None, **options):
        require_demo()
        if not ExamFormat.objects.filter(mode=mode).exists():
            raise CommandError("Formats absents : lancez d'abord « manage.py seed_formats ».")
        if total is not None:
            self.fill(mode, total)
            return
        if draft:
            test = make_dev_draft(mode)
            self.stdout.write(
                self.style.SUCCESS(
                    f"Test factice importé en brouillon : {test} "
                    f"({test.test_items.count()} items). "
                    "Relisez-le dans le back-office, page Tests."
                )
            )
            return
        test = make_dev_test(mode)
        self.stdout.write(
            self.style.SUCCESS(
                f"Test factice créé et publié : {test} ({test.test_items.count()} items)."
            )
        )

    def fill(self, mode, total):
        published = Test.objects.filter(format__mode=mode, status=Test.Status.PUBLISHED)
        missing = max(0, total - published.count())
        for n in range(missing):
            test = make_dev_test(mode)
            self.stdout.write(f"{n + 1} / {missing} : {test}")
        self.stdout.write(
            self.style.SUCCESS(f"{published.count()} tests publiés dans le mode {mode}.")
        )
