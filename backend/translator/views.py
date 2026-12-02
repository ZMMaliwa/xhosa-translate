from django.db.models import Q
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from . import services
from .models import GlossaryTerm, Translation
from .serializers import GlossaryTermSerializer, TranslateRequestSerializer, TranslationSerializer


class TranslateThrottle(AnonRateThrottle):
    rate = "60/hour"  # keeps a free 512 MB server responsive on a public demo


@api_view(["POST"])
@throttle_classes([TranslateThrottle])
def translate(request):
    req = TranslateRequestSerializer(data=request.data)
    req.is_valid(raise_exception=True)
    text, direction = req.validated_data["text"], req.validated_data["direction"]

    result = services.translate(text, direction)

    record = Translation.objects.create(
        direction=direction, source_text=text, translated_text=result.translation, mode=result.mode
    )
    record.terms_used.set([t for t, _ in result.terms])

    return Response(
        {
            "id": record.id,
            "translation": result.translation,
            "mode": result.mode,
            "notes": result.notes,
            "confidence": result.confidence,
            "terms": [
                {**GlossaryTermSerializer(t).data, "score": score} for t, score in result.terms
            ],
        },
        status=status.HTTP_200_OK,
    )


@api_view(["GET"])
@throttle_classes([])  # the host polls this every few seconds; never rate-limit it
def health(request):
    return Response(
        {
            "ok": True,
            "ai": services.ai_provider() is not None,
            "mt": services.mt.is_available(),
            "engine": "ai" if services.ai_provider() else ("opus-mt" if services.mt.is_available() else "glossary"),
        }
    )


class GlossaryViewSet(
    mixins.ListModelMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    """List, search and add glossary terms. Edits and deletes are left to the Django admin."""

    serializer_class = GlossaryTermSerializer

    def get_queryset(self):
        qs = GlossaryTerm.objects.all()
        q = self.request.query_params.get("q")
        domain = self.request.query_params.get("domain")
        if q:
            qs = qs.filter(Q(xhosa__icontains=q) | Q(english__icontains=q))
        if domain:
            qs = qs.filter(domain=domain)
        return qs

    def perform_create(self, serializer):
        serializer.save()
        services.invalidate_index()


class HistoryViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = TranslationSerializer

    def get_queryset(self):
        return Translation.objects.all()[:20]

    def list(self, request, *args, **kwargs):
        # Fixed short list, no pagination needed.
        return Response(self.get_serializer(self.get_queryset(), many=True).data)
