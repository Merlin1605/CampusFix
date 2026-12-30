import os

import django
from django.core.handlers.wsgi import WSGIHandler

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Ordinea contează. django.setup() reconfigurează logging-ul și elimină handlerele existente,
# deci telemetria se atașează după el. Din același motiv nu folosim get_wsgi_application(),
# care ar apela setup() încă o dată. Instrumentarea trebuie să fie gata înainte de WSGIHandler().
django.setup()

if os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING"):
    from azure.monitor.opentelemetry import configure_azure_monitor

    os.environ.setdefault("OTEL_SERVICE_NAME", "campusfix-web")
    # Trafic mic, deci păstrăm toate cererile (implicit se eșantionează).
    configure_azure_monitor(logger_name="campusfix", sampling_ratio=1.0)

application = WSGIHandler()
