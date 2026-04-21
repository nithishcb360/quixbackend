from rest_framework import serializers

from accounts.models import TenantGroup, User
from master.models import Country, Platform
from testapp.models import (Designation, Domain, OrgStatus, Priority, Project,
                            ProjectHeader, Tag, TestCaseEnv)


# All ChoiceSerializer only have value and label field
# All ListSerilizer
# All DetailSerializer
class UserChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "id",
            "name",
            "email",
        )


class ProjectChoiceSerializer1(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = (
            "id",
            "title",
        )


class TagChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = (
            "id",
            "title",
        )


class TestCaseEnvChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = TestCaseEnv
        fields = (
            "id",
            "title",
        )


class DomainChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Domain
        fields = (
            "id",
            "title",
        )


class PriorityChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Priority
        fields = (
            "id",
            "title",
        )


class OrgStatusChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrgStatus
        fields = (
            "id",
            "title",
        )


class CountryChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Country
        fields = ("id", "country_name", "country_code")


class PlatformChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Platform
        fields = (
            "id",
            "title",
        )


class ProjectHeaderChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectHeader
        fields = (
            "id",
            "key",
        )


class DesignationChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Designation
        fields = (
            "id",
            "title",
        )


class ChoiceCommonGetSerializer(serializers.Serializer):
    tenant_id = serializers.IntegerField(required=False)  # for admin
    master = serializers.BooleanField(default=False)


class TenantGroupChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantGroup
        fields = (
            "id",
            "name",
        )


# api/v1/common/userchoice/
