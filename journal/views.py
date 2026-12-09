import csv
from datetime import date,timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q,Count
from django.http import HttpResponse,JsonResponse
from django.shortcuts import get_object_or_404,redirect,render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods,require_safe
from .models import StudyGroup,Enrollment,Lesson,Attendance


def groups_for(user):
    qs=StudyGroup.objects.select_related('course').filter(active=True,course__active=True)
    return qs if user.is_superuser else qs.filter(teachers=user)


def roster(group,day,lesson=None):
    # Past lessons keep existing marks even when enrollment dates change.
    eligible=Q(joined_on__lte=day)&(Q(left_on__isnull=True)|Q(left_on__gte=day))
    if lesson: eligible |= Q(marks__lesson=lesson)
    return group.enrollments.filter(eligible).select_related('student').distinct().order_by('student__name','pk')


def stats(group):
    return group.enrollments.select_related('student').annotate(
        present=Count('marks',filter=Q(marks__lesson__group=group,marks__status__in=['was','late'])),
        absent=Count('marks',filter=Q(marks__lesson__group=group,marks__status='wasnt')),
        excused=Count('marks',filter=Q(marks__lesson__group=group,marks__status='excused')),
        late=Count('marks',filter=Q(marks__lesson__group=group,marks__status='late')),
    ).order_by('student__name','pk')

@never_cache
@login_required
@require_safe
def dashboard(request):
    today=timezone.localdate()
    groups=groups_for(request.user).prefetch_related('schedule')
    cards=[]
    for group in groups:
        days={s.weekday for s in group.schedule.all()}
        upcoming=next((today+timedelta(days=n) for n in range(7) if (today+timedelta(days=n)).weekday() in days),None)
        cards.append({'group':group,'count':roster(group,today).count(),'next':upcoming,'today':today.weekday() in days or group.lessons.filter(date=today).exists()})
    return render(request,'dashboard.html',{'cards':cards,'today':today,'total_students':sum(c['count'] for c in cards)})

@never_cache
@login_required
@require_safe
def group_detail(request,pk):
    group=get_object_or_404(groups_for(request.user),pk=pk)
    today=timezone.localdate()
    rows=[]
    for item in stats(group):
        marked=item.present+item.absent
        rows.append({'enrollment':item,'rate':round(item.present*100/marked) if marked else None})
    lessons=group.lessons.annotate(mark_count=Count('marks',filter=~Q(marks__status='unmarked')))[:30]
    return render(request,'group.html',{'group':group,'rows':rows,'lessons':lessons,'today':today})

@never_cache
@login_required
@require_http_methods(['GET','POST'])
def attendance(request,pk):
    group=get_object_or_404(groups_for(request.user),pk=pk)
    today=timezone.localdate()
    raw=request.POST.get('date') if request.method=='POST' else request.GET.get('date',today.isoformat())
    try: day=date.fromisoformat(raw or '')
    except ValueError: return HttpResponse('Некорректная дата.',status=400)
    lesson=group.lessons.filter(date=day).first()
    scheduled=group.schedule.filter(weekday=day.weekday()).exists()
    allowed=day<=today and (scheduled or lesson is not None)
    enrollments=list(roster(group,day,lesson))
    previous={m.enrollment_id:m.status for m in lesson.marks.all()} if lesson else {}
    error=''
    if request.method=='POST':
        if not allowed: return HttpResponse('Урок нельзя отмечать в эту дату.',status=400)
        topic=request.POST.get('topic','').strip()
        homework=request.POST.get('homework','').strip()
        submitted={e.pk:request.POST.get(f'status_{e.pk}') for e in enrollments}
        if len(topic)>200 or len(homework)>2000 or any(v not in Attendance.Status.values for v in submitted.values()):
            error='Проверьте все отметки и длину темы или задания.'
        else:
            with transaction.atomic():
                # Serialize saves by group and recheck permissions/roster under lock.
                locked=get_object_or_404(groups_for(request.user).select_for_update(of=('self',)),pk=pk)
                existing=locked.lessons.filter(date=day).first()
                if not existing and not locked.schedule.filter(weekday=day.weekday()).exists(): return HttpResponse('Расписание изменилось. Обновите страницу.',status=409)
                if set(submitted)!=set(roster(locked,day,existing).values_list('pk',flat=True)):
                    return HttpResponse('Список учеников изменился. Обновите страницу.',status=409)
                lesson,_=Lesson.objects.get_or_create(group=locked,date=day)
                lesson.topic=topic;lesson.homework=homework;lesson.save(update_fields=['topic','homework'])
                for e in enrollments:
                    Attendance.objects.update_or_create(lesson=lesson,enrollment=e,defaults={'status':submitted[e.pk],'marked_by':request.user})
            messages.success(request,'Посещаемость и тема урока сохранены.')
            return redirect(reverse('attendance',args=[pk])+'?date='+day.isoformat())
        previous={k:v for k,v in submitted.items() if v in Attendance.Status.values}
    rows=[{'enrollment':e,'status':previous.get(e.pk,'unmarked')} for e in enrollments]
    return render(request,'attendance.html',{'group':group,'day':day,'day_iso':day.isoformat(),'today_iso':today.isoformat(),'rows':rows,'lesson':lesson,'choices':Attendance.Status.choices,'allowed':allowed,'error':error,'topic':request.POST.get('topic','') if request.method=='POST' else (lesson.topic if lesson else ''),'homework':request.POST.get('homework','') if request.method=='POST' else (lesson.homework if lesson else '')})


def csv_cell(value):
    s=str(value)
    return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r','\n')) else s

@never_cache
@login_required
@require_safe
def export_csv(request,pk):
    group=get_object_or_404(groups_for(request.user),pk=pk)
    response=HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition']=f'attachment; filename="attendance-group-{pk}.csv"'
    response.write('\ufeff')
    writer=csv.writer(response)
    writer.writerow(['Дата','Ученик','Статус'])
    marks=Attendance.objects.filter(lesson__group=group,enrollment__group=group).exclude(status='unmarked').select_related('lesson','enrollment__student').order_by('-lesson__date','enrollment__student__name')
    for mark in marks.iterator(): writer.writerow([mark.lesson.date,csv_cell(mark.enrollment.student.name),mark.get_status_display()])
    return response

@require_safe
def health(request): return JsonResponse({'status':'ok'})
