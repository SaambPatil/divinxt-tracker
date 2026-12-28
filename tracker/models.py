from django.db import models


class Season(models.Model):
    name = models.CharField(max_length=100)  # e.g. DIVINXT 2.0
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Team(models.Model):
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name='teams')
    name = models.CharField(max_length=50)  # Editable anytime

    class Meta:
        unique_together = ('season', 'name')
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.season.name})"


class Member(models.Model):
    ROLE_CHOICES = [
        ('MENTOR', 'Mentor'),
        ('CAPTAIN', 'Captain'),
        ('VICE_CAPTAIN', 'Vice Captain'),
        ('MEMBER', 'Member'),
    ]
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='members')
    name = models.CharField(max_length=100)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='MEMBER')
    joined_at = models.DateField(null=True, blank=True)
    left_at = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['team', 'name']

    def __str__(self):
        return f"{self.name} - {self.team.name} ({self.get_role_display()})"


class ScoringRule(models.Model):
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name='rules')
    name = models.CharField(max_length=100)
    points = models.IntegerField()
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        sign = '+' if self.points >= 0 else ''
        return f"{self.name} ({sign}{self.points})"


class SabhaSession(models.Model):
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name='sessions')
    week_number = models.PositiveIntegerField()
    date = models.DateField()
    title = models.CharField(max_length=100, blank=True, help_text="Optional: e.g. Special Game Name")
    is_locked = models.BooleanField(default=False)

    class Meta:
        unique_together = ('season', 'week_number')
        ordering = ['week_number']

    def __str__(self):
        return f"Sabha {self.week_number} - {self.date.strftime('%d %b %Y')}"


class ScoreEntry(models.Model):
    """Stores the exact rule name and point value at entry time (snapshot)."""
    session = models.ForeignKey(SabhaSession, on_delete=models.CASCADE, related_name='entries')
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='entries')
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='entries')
    rule = models.ForeignKey(ScoringRule, on_delete=models.SET_NULL, null=True, blank=True)
    rule_name_snapshot = models.CharField(max_length=100)
    points_snapshot = models.IntegerField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('session', 'member', 'rule_name_snapshot')

    def __str__(self):
        return f"W{self.session.week_number} | {self.member.name} | {self.rule_name_snapshot}: {self.points_snapshot}"


class GameScore(models.Model):
    """Separate points earned by a team in the Sabha's game."""
    session = models.ForeignKey(SabhaSession, on_delete=models.CASCADE, related_name='game_scores')
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='game_scores')
    game_name = models.CharField(max_length=100, blank=True, default='Sabha Game')
    points = models.IntegerField(default=0)
    notes = models.CharField(max_length=200, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('session', 'team')

    def __str__(self):
        return f"W{self.session.week_number} | {self.team.name} | {self.game_name}: {self.points}"