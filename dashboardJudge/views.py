from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from customUser.decorators import judge_required
from django.conf import settings
from django.contrib import messages
from googleapiclient.discovery import build
from google.oauth2 import service_account
from django.db.models import Avg, Sum, Min, Max
from django.shortcuts import get_object_or_404
from customUser.models import Participant, CustomUser, Judge
from scores.models import Score
import os
from django.dispatch import Signal
from scores.signals import score_created
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
import logging
logger = logging.getLogger(__name__)
from .forms import usersForm
from django.db.models import Q
from customUser.models import Participant
from collections import defaultdict

def create_score(judge, participant):
    score_created.send(sender=None, judge=judge, participant=participant)
    print("working!")

@judge_required
@login_required
# def dashboard(request):
    
#     return render(request, 'dashboardJudge/dashboard.html')

def dashboard(request):
    # Assuming you have some logic to determine the default panel_id
    default_panel_id = 1
    selected_panel_id = request.GET.get('panel_id', default_panel_id)

    context = {'selected_panel_id': selected_panel_id}
    return render(request, 'dashboardJudge/dashboard.html', context)


@judge_required
@login_required
def judge(request, participant_username):
    if not participant_username == "choose_participant":
        user = get_object_or_404(CustomUser, username= participant_username)
        participant = get_object_or_404(Participant, user=user)
        embed_link = participant.ppt_link
    
        # Trigger the score creation
        judge = request.user.judge  # Assuming the logged-in user is a judge
        create_score(judge, participant)
        print("judge working")
        
        return render(request, 'dashboardJudge/judging.html', {'embed_link': embed_link, 'participant_id': participant.user.id, 'participant_name':participant.user, 'judge_id': judge.user.id } )
    
    else:
        messages.success(request, 'Choose a participant')
        return redirect('judge_participants')

@judge_required
@login_required
# def leaderboard(request, panel_id=None):

#     if panel_id is None:
#         # Default to the first panel if no panel_id is provided
#         panel_id = 1
    

#     participants = Participant.objects.filter(rank__gt=0).order_by('rank')

#     participants = participants.filter(Q(scores__judge__panel_id=panel_id))
#     context = {'participants': participants}
#     return render(request, 'dashboardJudge/leaderboard.html', context)

def leaderboard(request):
    # Aggregate scores for Panel 1
    panel_1_scores = (
        Score.objects.filter(participant__panel_id=1)
        .values('participant__user_id', 'participant__track', 'participant__user__username', 'parameters')
        .annotate(aggregated_score=Avg('total'))  # Aggregate scores for each participant
    )

    # Aggregate scores for Panel 2
    panel_2_scores = (
        Score.objects.filter(participant__panel_id=2)
        .values('participant__user_id', 'participant__track', 'participant__user__username', 'parameters')
        .annotate(aggregated_score=Avg('total'))
    )

    # Normalize scores separately for each panel
    def normalize_scores(scores):
        min_score = min(scores, key=lambda x: x['aggregated_score'])['aggregated_score'] if scores else 0
        max_score = max(scores, key=lambda x: x['aggregated_score'])['aggregated_score'] if scores else 1
        for score in scores:
            normalized = (
                (score['aggregated_score'] - min_score) / (max_score - min_score) * 100
                if max_score > min_score
                else 0
            )
            score['normalized_score'] = round(normalized, 2)
        return scores

    # Normalize panel-wise scores
    panel_1_scores = normalize_scores(list(panel_1_scores))
    panel_2_scores = normalize_scores(list(panel_2_scores))

    # Combine scores from both panels for track-wise leaderboard
    all_scores = panel_1_scores + panel_2_scores

    # Group participants by track for the track-wise leaderboard
    track_wise_leaderboard = {}
    for entry in all_scores:
        track = entry['participant__track']
        if track not in track_wise_leaderboard:
            track_wise_leaderboard[track] = []
        track_wise_leaderboard[track].append(entry)

    # Sort each track leaderboard by normalized score (Descending)
    for track in track_wise_leaderboard:
        track_wise_leaderboard[track].sort(key=lambda x: x['normalized_score'], reverse=True)

    # Sort panel-wise leaderboards by normalized score (Descending)
    panel_1_scores.sort(key=lambda x: x['normalized_score'], reverse=True)
    panel_2_scores.sort(key=lambda x: x['normalized_score'], reverse=True)

    # Accumulate innovation scores manually
    innovation_scores = defaultdict(lambda: {'username': '', 'track': '', 'innovation_score': 0})

    for score in all_scores:
        participant_id = score['participant__user_id']  # Access dictionary keys
        username = score['participant__user__username']
        track = score['participant__track']
        parameters = score.get('parameters', {})  # Access the 'parameters' field safely

        # Ensure parameters is a valid dictionary (e.g., not a string)
        if isinstance(parameters, str):
            parameters = json.loads(parameters)

        # Extract the 'p1' value (default to 0 if not present)
        p1_score = parameters.get('p1', 0)

        # Accumulate scores for each participant
        innovation_scores[participant_id]['username'] = username
        innovation_scores[participant_id]['track'] = track
        innovation_scores[participant_id]['innovation_score'] += p1_score

    # Convert to list and normalize scores
    innovation_scores_list = [
        {
            'user_id': user_id,
            'username': data['username'],
            'track': data['track'],
            'innovation_score': data['innovation_score'],
        }
        for user_id, data in innovation_scores.items()
    ]

    # Normalize Innovation Scores
    def normalize_innovation(scores):
        min_innovation = min(scores, key=lambda x: x['innovation_score'])['innovation_score'] if scores else 0
        max_innovation = max(scores, key=lambda x: x['innovation_score'])['innovation_score'] if scores else 1
        for score in scores:
            normalized = (
                (score['innovation_score'] - min_innovation) / (max_innovation - min_innovation) * 100
                if max_innovation > min_innovation
                else 0
            )
            score['normalized_innovation_score'] = round(normalized, 2)
        return scores

    innovation_leaderboard = normalize_innovation(innovation_scores_list)
    innovation_leaderboard.sort(key=lambda x: x['normalized_innovation_score'], reverse=True)

    # Function to compute average normalized scores
    def compute_avg_scores(entries, key_name='normalized_score'):
        aggregated_scores = defaultdict(lambda: {'count': 0, 'total': 0, 'entry': None})

        for entry in entries:
            user_id = entry['participant__user_id']
            if user_id not in aggregated_scores:
                aggregated_scores[user_id]['entry'] = entry.copy()  # Copy initial entry

            aggregated_scores[user_id]['total'] += entry[key_name]
            aggregated_scores[user_id]['count'] += 1

        # Compute average scores
        averaged_scores = []
        for user_id, data in aggregated_scores.items():
            avg_score = data['total'] / data['count']
            data['entry'][key_name] = round(avg_score, 2)  # Update with averaged score
            averaged_scores.append(data['entry'])

        return sorted(averaged_scores, key=lambda x: x[key_name], reverse=True)

    # Process each leaderboard with averaging
    for track in track_wise_leaderboard:
        track_wise_leaderboard[track] = compute_avg_scores(track_wise_leaderboard[track])

    panel_1_scores = compute_avg_scores(panel_1_scores)
    panel_2_scores = compute_avg_scores(panel_2_scores)

    # Function to compute average for innovation leaderboard
    def compute_avg_innovation(innovation_scores):
        aggregated_innovation = defaultdict(lambda: {'count': 0, 'total': 0, 'entry': None})

        for entry in innovation_scores:
            user_id = entry['user_id']
            if user_id not in aggregated_innovation:
                aggregated_innovation[user_id]['entry'] = entry.copy()

            aggregated_innovation[user_id]['total'] += entry['normalized_innovation_score']
            aggregated_innovation[user_id]['count'] += 1

        # Compute average scores
        avg_innovation_scores = []
        for user_id, data in aggregated_innovation.items():
            avg_score = data['total'] / data['count']
            data['entry']['normalized_innovation_score'] = round(avg_score, 2)
            avg_innovation_scores.append(data['entry'])

        return sorted(avg_innovation_scores, key=lambda x: x['normalized_innovation_score'], reverse=True)

    innovation_leaderboard = compute_avg_innovation(innovation_leaderboard)

    print(track_wise_leaderboard, panel_1_scores, panel_2_scores, innovation_leaderboard)

    context = {
        'track_wise_leaderboard': track_wise_leaderboard,
        'panel_1_leaderboard': panel_1_scores,
        'panel_2_leaderboard': panel_2_scores,
        'innovation_leaderboard': innovation_leaderboard,
    }

    return render(request, 'dashboardJudge/leaderboard.html', context)

@judge_required
@login_required
def participants(request):
    panel_id = request.user.judge.panel_id
    judge = request.user.judge

    # Fetch all participants in the same panel
    participants_in_panel = Participant.objects.filter(panel_id=panel_id)

    # Fetch participants who already have a non-zero score from this judge
    judged_participants = Score.objects.filter(
        judge=judge
    ).exclude(total=0).values_list('participant_id', flat=True)

    # Fetch participants who have not been judged by this judge or whose score is 0
    available_participants = participants_in_panel.exclude(
        pk__in=judged_participants
    )

    # Fetch related CustomUser objects for the filtered participants
    users = CustomUser.objects.filter(
        is_participant=True,
        participant__in=available_participants
    ).select_related('participant')

    return render(request, 'dashboardJudge/participants.html', {'users': users})


@judge_required
@login_required
def create_score_view(request, participant_id, judge_id):
    if request.method == 'POST':
        score_data = request.POST.dict()
        print(request)

        # Extract the parameter values from the score_data dictionary
        p1 = float(score_data.get('p1', 0)) * 0.25
        p2 = float(score_data.get('p2', 0)) * 0.25
        p3 = float(score_data.get('p3', 0)) * 0.10
        p4 = float(score_data.get('p4', 0)) * 0.10
        p5 = float(score_data.get('p5', 0)) * 0.10
        p6 = float(score_data.get('p6', 0)) * 0.10
        p7 = float(score_data.get('p7', 0)) * 0.10

        # Calculate the total score
        total_score = p1 + p2 + p3 + p4 + p5 + p6 + p7

        # Get the participant and judge objects
        participant = Participant.objects.get(pk=participant_id)
        judge = Judge.objects.get(pk=judge_id)

        existing_score = Score.objects.filter(participant=participant, judge=judge).first()

        if existing_score:
            # Update the existing score
            existing_score.total = total_score
            existing_score.parameters = {
                'p1': p1,
                'p2': p2,
                'p3': p3,
                'p4': p4,
                'p5': p5,
                'p6': p6,
                'p7': p7
            }
            existing_score.save()
        else:
            # Create a new score
            score = Score(total=total_score, parameters={
                'p1': p1,
                'p2': p2,
                'p3': p3,
                'p4': p4,
                'p5': p5,
                'p6': p6,
                'p7': p7
            }, participant=participant, judge=judge)
            score.save()

        assign_rank_to_participant(participant.panel_id)
        
        messages.success(request, 'Judged Successfully')

        return redirect('judge_participants')
    
    else:
        return JsonResponse({'message': 'Invalid request method'})
    

# def userForm(request):
#     fn=usersForm()
#     data={'score':fn}
#     try:
#         if request.method=="POST":
#             p1=int(request.POST.get('p1'))
#             data ={
#                 'form': fn
#             }
#     except:
#         print("Error:!!")
    

def assign_rank_to_participant(panel_id):
    participants_panel = Participant.objects.filter(rank__gt=0, panel_id=panel_id).order_by('-total_score')

    for index, participant in enumerate(participants_panel):
        participant.rank = index + 1
        participant.save()