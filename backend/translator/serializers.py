from rest_framework import serializers

from .models import GlossaryTerm, Translation


class GlossaryTermSerializer(serializers.ModelSerializer):
    class Meta:
        model = GlossaryTerm
        fields = ["id", "xhosa", "english", "part_of_speech", "domain", "notes"]

    def validate(self, attrs):
        for f in ("xhosa", "english"):
            if f in attrs:
                attrs[f] = attrs[f].strip()
        return attrs


class TranslateRequestSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=2000, trim_whitespace=True)
    direction = serializers.ChoiceField(choices=Translation.Direction.choices)


class TranslationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Translation
        fields = ["id", "direction", "source_text", "translated_text", "mode", "created_at"]
