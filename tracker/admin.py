from django.contrib import admin
from .models import Season, Team, Member, ScoringRule, SabhaSession, ScoreEntry, GameScore


@admin.register(Season)
class SeasonAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active', 'created_at')


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ('name', 'season')
    list_filter = ('season',)


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ('name', 'team', 'role', 'is_active', 'joined_at', 'left_at')
    list_filter = ('team', 'role', 'is_active')
    search_fields = ('name',)


@admin.register(ScoringRule)
class ScoringRuleAdmin(admin.ModelAdmin):
    list_display = ('name', 'points', 'season', 'is_active', 'order')
    list_filter = ('season', 'is_active')
    list_editable = ('points', 'is_active', 'order')


@admin.register(SabhaSession)
class SabhaSessionAdmin(admin.ModelAdmin):
    list_display = ('week_number', 'date', 'title', 'season', 'is_locked')
    list_filter = ('season', 'is_locked')
    list_editable = ('date', 'title', 'is_locked')


@admin.register(ScoreEntry)
class ScoreEntryAdmin(admin.ModelAdmin):
    list_display = ('session', 'team', 'member', 'rule_name_snapshot', 'points_snapshot')
    list_filter = ('session', 'team', 'rule_name_snapshot')
    search_fields = ('member__name',)


@admin.register(GameScore)
class GameScoreAdmin(admin.ModelAdmin):
    list_display = ('session', 'team', 'game_name', 'points', 'notes')
    list_filter = ('session', 'team')
    list_editable = ('points', 'game_name')