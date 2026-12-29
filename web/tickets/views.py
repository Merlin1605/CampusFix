import logging

from azure.core.exceptions import AzureError
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from . import services, storage
from .forms import RegisterForm, StatusForm, TicketForm
from .models import Ticket

logger = logging.getLogger("campusfix")


def _visible_tickets(user):
    """Studentul își vede doar sesizările lui; administratorul le vede pe toate."""
    tickets = Ticket.objects.select_related("author")
    return tickets if user.is_staff else tickets.filter(author=user)


@login_required
@require_GET
def ticket_list(request):
    tickets = _visible_tickets(request.user)
    status = request.GET.get("status", "")
    category = request.GET.get("category", "")
    query = request.GET.get("q", "").strip()
    if status in Ticket.Status.values:
        tickets = tickets.filter(status=status)
    if category in Ticket.Category.values:
        tickets = tickets.filter(category=category)
    if query:
        tickets = tickets.filter(Q(title__icontains=query) | Q(room__icontains=query))
    params = request.GET.copy()
    params.pop("page", None)
    return render(
        request,
        "tickets/list.html",
        {
            "page": Paginator(tickets, 12).get_page(request.GET.get("page")),
            "statuses": Ticket.Status.choices,
            "categories": Ticket.Category.choices,
            "status": status,
            "category": category,
            "q": query,
            "querystring": params.urlencode(),
        },
    )


@login_required
def ticket_create(request):
    form = TicketForm(request.POST or None, request.FILES or None)
    if request.method == "POST":
        if form.is_valid():
            try:
                ticket = services.create_ticket(form, request.user)
            except AzureError:
                logger.exception("photo_upload_failed")
                form.add_error("photo", "Poza nu a putut fi salvată. Încearcă din nou.")
                return render(request, "tickets/create.html", {"form": form}, status=503)
            messages.success(request, "Sesizarea a fost trimisă.")
            return redirect("ticket_detail", pk=ticket.pk)
        codes = [e.code for errors in form.errors.as_data().values() for e in errors]
        logger.warning("ticket_rejected codes=%s", ",".join(map(str, codes)))
        return render(request, "tickets/create.html", {"form": form}, status=422)
    return render(request, "tickets/create.html", {"form": form})


@login_required
@require_GET
def ticket_detail(request, pk):
    ticket = get_object_or_404(_visible_tickets(request.user), pk=pk)
    return render(
        request,
        "tickets/detail.html",
        {"ticket": ticket, "history": ticket.history.select_related("changed_by")},
    )


@login_required
@require_POST
def ticket_status(request, pk):
    if not request.user.is_staff:
        raise PermissionDenied
    get_object_or_404(Ticket, pk=pk)
    form = StatusForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Status sau comentariu invalid.")
    else:
        try:
            services.change_status(pk, form.cleaned_data["status"], request.user, form.cleaned_data["comment"])
            messages.success(request, "Statusul a fost actualizat.")
        except services.InvalidTransition as error:
            messages.error(request, str(error))
    return redirect("ticket_detail", pk=pk)


@login_required
@require_GET
def ticket_photo(request, pk, kind):
    """Pozele trec prin aplicație: storage-ul nu e public, iar accesul se verifică la fiecare cerere."""
    ticket = get_object_or_404(_visible_tickets(request.user), pk=pk)
    if kind == "original":
        container, name = settings.PHOTOS_CONTAINER, ticket.photo_blob
    elif kind == "miniatura" and ticket.thumbnail_blob:
        container, name = settings.THUMBNAILS_CONTAINER, ticket.thumbnail_blob
    else:
        raise Http404
    try:
        chunks, content_type = storage.open_blob(container, name)
    except AzureError:
        logger.exception("photo_read_failed ticket_id=%s", ticket.pk)
        raise Http404
    response = StreamingHttpResponse(chunks, content_type=content_type)
    response["Cache-Control"] = "private, max-age=3600"
    return response


def register(request):
    if request.user.is_authenticated:
        return redirect("ticket_list")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect("ticket_list")
    return render(request, "registration/register.html", {"form": form})


@login_required
@require_GET
def fault(request):
    if not (settings.FAULT_INJECTION and request.user.is_staff):
        raise Http404
    raise RuntimeError("Eroare provocată intenționat pentru testarea alertei")
