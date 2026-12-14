from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import (
    DateInvitation,
    Interaction,
    ProfileViewHistory,
    User,
    UserPhoto,
)


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "password",
            "first_name",
            "last_name",
            "middle_name",
            "gender",
            "age",
            "city",
            "hobbies",
            "status",
            "is_private",
            "show_age",
            "contact_info",
        )

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class UserPhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserPhoto
        fields = ("id", "image", "is_main", "uploaded_at")
        read_only_fields = ("id", "uploaded_at")


class UserProfileSerializer(serializers.ModelSerializer):
    photos = UserPhotoSerializer(many=True, read_only=True)
    main_photo = serializers.SerializerMethodField()
    likes_count = serializers.IntegerField(read_only=True)
    age = serializers.SerializerMethodField()
    contact_info = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "first_name",
            "last_name",
            "middle_name",
            "gender",
            "age",
            "city",
            "hobbies",
            "status",
            "likes_count",
            "main_photo",
            "photos",
            "contact_info",
        )

    def get_main_photo(self, obj):
        photos = list(obj.photos.all())
        if not photos:
            return None
        request = self.context.get("request")
        url = photos[0].image.url
        return request.build_absolute_uri(url) if request else url

    def get_age(self, obj):
        request = self.context.get("request")
        if request and request.user == obj:
            return obj.age
        return obj.age if obj.show_age else None

    def get_contact_info(self, obj):
        """Контакты видны владельцу или при взаимном лайке."""
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        if request.user == obj or not obj.is_private:
            return obj.contact_info

        mutual_likes_ids = self.context.get("mutual_likes_ids")
        if mutual_likes_ids is not None:
            return obj.contact_info if obj.id in mutual_likes_ids else None

        is_mutual = (
            Interaction.objects.filter(
                from_user=request.user,
                to_user=obj,
                action=Interaction.Action.LIKE,
            ).exists()
            and Interaction.objects.filter(
                from_user=obj,
                to_user=request.user,
                action=Interaction.Action.LIKE,
            ).exists()
        )
        return obj.contact_info if is_mutual else None


class UserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "first_name",
            "last_name",
            "middle_name",
            "gender",
            "age",
            "city",
            "hobbies",
            "status",
            "is_private",
            "show_age",
            "contact_info",
        )


class InteractionCreateSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=Interaction.Action.choices)


class InteractionHistorySerializer(serializers.ModelSerializer):
    user = UserProfileSerializer(source="to_user", read_only=True)

    class Meta:
        model = Interaction
        fields = ("id", "user", "action", "created_at")


class IncomingLikeSerializer(serializers.ModelSerializer):
    user = UserProfileSerializer(source="from_user", read_only=True)

    class Meta:
        model = Interaction
        fields = ("id", "user", "created_at")


class ProfileViewHistorySerializer(serializers.ModelSerializer):
    user = UserProfileSerializer(source="viewed_user", read_only=True)

    class Meta:
        model = ProfileViewHistory
        fields = ("id", "user", "viewed_at")


class DateInvitationSerializer(serializers.ModelSerializer):
    sender_email = serializers.EmailField(source="sender.email", read_only=True)
    receiver_email = serializers.EmailField(
        source="receiver.email", read_only=True
    )
    sender_contacts = serializers.SerializerMethodField()
    receiver_contacts = serializers.SerializerMethodField()

    class Meta:
        model = DateInvitation
        fields = (
            "id",
            "sender",
            "sender_email",
            "sender_contacts",
            "receiver",
            "receiver_email",
            "receiver_contacts",
            "message",
            "status",
            "created_at",
        )
        read_only_fields = ("id", "sender", "status", "created_at")

    def get_sender_contacts(self, obj):
        return obj.sender.contact_info

    def get_receiver_contacts(self, obj):
        return obj.receiver.contact_info

    def create(self, validated_data):
        validated_data["sender"] = self.context["request"].user
        try:
            return DateInvitation.objects.create(**validated_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"detail": exc.messages})
