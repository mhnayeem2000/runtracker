from django.contrib import admin

from .models import GroupCompetition, GroupInvitation, GroupMembership, RunningGroup

admin.site.register(RunningGroup)
admin.site.register(GroupMembership)
admin.site.register(GroupInvitation)
admin.site.register(GroupCompetition)
