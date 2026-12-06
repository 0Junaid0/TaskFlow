import factory

from apps.accounts.tests.factories import UserFactory
from apps.projects.models import Project, ProjectMember
from apps.workspaces.tests.factories import WorkspaceFactory


class ProjectFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Project

    workspace = factory.SubFactory(WorkspaceFactory)
    name = factory.Sequence(lambda n: f"Project {n}")
    key = factory.Sequence(lambda n: f"PRJ{n}")
    description = factory.Faker("sentence")
    status = Project.Status.ACTIVE
    priority = Project.Priority.MEDIUM
    created_by = factory.SubFactory(UserFactory)


class ProjectMemberFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ProjectMember

    project = factory.SubFactory(ProjectFactory)
    user = factory.SubFactory(UserFactory)
    role = ProjectMember.Role.CONTRIBUTOR
