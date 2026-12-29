import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Trebuie apelat înainte de crearea aplicației Django, ca să fie instrumentate cererile și SQL-ul.
if os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING"):
    from azure.monitor.opentelemetry import configure_azure_monitor

    os.environ.setdefault("OTEL_SERVICE_NAME", "campusfix-web")
    configure_azure_monitor(logger_name="campusfix")

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()
