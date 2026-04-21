from django.db import transaction
from master.models import Tag
from testapp.models import TestCase
def run():
    testcases = TestCase.objects.select_related('tag', 'project').all()
    tags_to_update = []

    for testcase in testcases:
        tag = testcase.tag
        if tag:
            tag.project = testcase.project if testcase.project else None
            tags_to_update.append(tag)

    Tag.objects.bulk_update(tags_to_update, ['project'])
    print("Done, Updated project id for all tags.")