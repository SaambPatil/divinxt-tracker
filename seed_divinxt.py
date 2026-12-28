import os
import datetime
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from tracker.models import Season, Team, Member, ScoringRule, SabhaSession

season, _ = Season.objects.get_or_create(name='DIVINXT 2.0', defaults={'is_active': True})

# 1. Editable Scoring Rules
rules = [
    ('PRESENT', 100, 1),
    ('ARRIVED BEFORE 9:15', 100, 2),
    ('AMBRISH SHIRT/TSHIRT', 100, 3),
    ('ABSENT', -50, 4),
]
for name, pts, order in rules:
    ScoringRule.objects.get_or_create(
        season=season,
        name=name,
        defaults={'points': pts, 'order': order, 'is_active': True}
    )

# 2. 12 Weekly Friday Sabhas starting Jan 8, 2027 (first Friday)
start_date = datetime.date(2027, 1, 8)
for week in range(1, 13):
    SabhaSession.objects.get_or_create(
        season=season,
        week_number=week,
        defaults={'date': start_date + datetime.timedelta(days=(week - 1) * 7)}
    )

# 3. 4 Teams with Mentors, Captains, Vice Captains & Members
roster = {
    'Team A': [
        ('BHAVESH WAGHELA', 'MENTOR'),
        ('HARSH TRIVEDI', 'MENTOR'),
        ('HARSHIL PADIYAR', 'CAPTAIN'),
        ('BHAVYA JAIN', 'VICE_CAPTAIN'),
        ('AKSHAT LIMBACHIYA', 'MEMBER'),
        ('AVINASH NADKAR', 'MEMBER'),
        ('DEEPESH PATEL', 'MEMBER'),
        ('JIGAR PARMAR', 'MEMBER'),
        ('SUJAL KURELIA', 'MEMBER'),
        ('VANDIT VARIA', 'MEMBER'),
    ],
    'Team B': [
        ('RAJ SURU', 'MENTOR'),
        ('SHYAM DAXINI', 'MENTOR'),
        ('MEHUL WAGHELA', 'CAPTAIN'),
        ('VISHAL BAROT', 'VICE_CAPTAIN'),
        ('KRUPESH PATEL', 'MEMBER'),
        ('SANKET BHADRESHWAR', 'MEMBER'),
        ('NAYAN DAMA', 'MEMBER'),
        ('RUSHI PATEL', 'MEMBER'),
        ('PRIT BHANUSALI', 'MEMBER'),
        ('HARSHAD SOLANKI', 'MEMBER'),
    ],
    'Team C': [
        ('VRUSHABH SHAH', 'MENTOR'),
        ('GAURAV GANDHI', 'MENTOR'),
        ('JAY LIMBACHIYA', 'CAPTAIN'),
        ('KAUSHAL PANDAV', 'VICE_CAPTAIN'),
        ('PIYUSH MANKAR', 'MEMBER'),
        ('HARSH JAIN', 'MEMBER'),
        ('PRATIK LAD', 'MEMBER'),
        ('SAMKIT MEHTA', 'MEMBER'),
        ('KAUSHIK RATHOD', 'MEMBER'),
        ('YASH JOBANPUTRA', 'MEMBER'),
    ],
    'Team D': [
        ('ANKIT BHATIA', 'MENTOR'),
        ('KUNAL DARJI', 'MENTOR'),
        ('CHIRAG MANDAVIYA', 'CAPTAIN'),
        ('MITHUL BHANSALI', 'VICE_CAPTAIN'),
        ('AKSHAY KAWA', 'MEMBER'),
        ('DHEERAJ YADAV', 'MEMBER'),
        ('SAGAR MANDVIYA', 'MEMBER'),
        ('KISHOR SHAH', 'MEMBER'),
        ('KRISH DESAI', 'MEMBER'),
        ('PAVITRA SHILODRE', 'MEMBER'),
    ],
}

for team_name, people in roster.items():
    team, _ = Team.objects.get_or_create(season=season, name=team_name)
    for person_name, role in people:
        Member.objects.get_or_create(team=team, name=person_name, defaults={'role': role})

print("Done! DIVINXT 2.0 seeded successfully.")