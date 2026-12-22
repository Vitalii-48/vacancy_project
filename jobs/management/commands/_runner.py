from django.db import connection

from jobs.exceptions import ParseNotAllowed
from jobs.models import ParseRun, Vacancy
from jobs.services import run_now


def run_and_report(command, sources) -> None:
    """Run the sources one after another and print a short result for each."""
    # Show which database we write to: it may be the live one.
    db = connection.settings_dict
    command.stdout.write(f"База: {db.get('HOST') or db['NAME']}")

    for source in sources:
        label = Vacancy.Source(source).label
        command.stdout.write(f"{label}...")
        try:
            run = run_now(source)
        except ParseNotAllowed as e:
            command.stdout.write(command.style.ERROR(f"{label}: {e}"))
            continue
        # A broken source is saved as a failed run and does not stop the others.
        if run.status == ParseRun.Status.SUCCESS:
            command.stdout.write(command.style.SUCCESS(f"{label}: {run.new_count} нових"))
        else:
            command.stdout.write(command.style.ERROR(f"{label}: {run.error}"))
