import factory

from apps.accounts.tests.factories import UserFactory
from apps.projects.tests.factories import ProjectFactory
from apps.tasks.models import Label, Task
from apps.workspaces.tests.factories import WorkspaceFactory


class LabelFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Label

    workspace = factory.SubFactory(WorkspaceFactory)
    name = factory.Sequence(lambda n: f"label-{n}")
    color = "#3b82f6"


class TaskFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Task

    project = factory.SubFactory(ProjectFactory)
    title = factory.Sequence(lambda n: f"Task {n}")
    description = factory.Faker("sentence")
    status = Task.Status.TODO
    priority = Task.Priority.MEDIUM
    reporter = factory.SubFactory(UserFactory)
