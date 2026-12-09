from datetime import timedelta
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import Course,Student,StudyGroup,Schedule,Enrollment,Lesson,Attendance

class JournalTests(TestCase):
    def setUp(self):
        U=get_user_model();self.teacher=U.objects.create_user('teacher',password='test-only-pass-123');self.other=U.objects.create_user('other',password='test-only-pass-123')
        c=Course.objects.create(name='Python');self.group=StudyGroup.objects.create(name='A',course=c);self.group.teachers.add(self.teacher)
        self.day=timezone.localdate();Schedule.objects.create(group=self.group,weekday=self.day.weekday())
        self.enrollment=Enrollment.objects.create(group=self.group,student=Student.objects.create(name='Test Student'),joined_on=self.day)
        self.url=f'/groups/{self.group.pk}/attendance/'
    def test_login_required(self):
        for path in ['/',self.url,f'/groups/{self.group.pk}/export/']:
            self.assertEqual(self.client.get(path).status_code,302)
    def test_other_teacher_denied(self):
        self.client.force_login(self.other)
        for path in [self.url,f'/groups/{self.group.pk}/',f'/groups/{self.group.pk}/export/']:
            self.assertEqual(self.client.get(path).status_code,404)
        self.assertEqual(self.client.post(self.url,{'date':self.day.isoformat()}).status_code,404)
    def test_save_and_update(self):
        self.client.force_login(self.teacher)
        self.assertContains(self.client.get(self.url),'Test Student')
        data={'date':self.day.isoformat(),'topic':'Python','homework':'Practice',f'status_{self.enrollment.pk}':'was'}
        self.assertEqual(self.client.post(self.url,data).status_code,302)
        self.assertEqual(Attendance.objects.get().status,'was')
        data[f'status_{self.enrollment.pk}']='wasnt'
        self.client.post(self.url,data)
        self.assertEqual(Attendance.objects.count(),1);self.assertEqual(Attendance.objects.get().status,'wasnt')
        self.assertContains(self.client.get(f'/groups/{self.group.pk}/export/'),'Test Student')
    def test_future_denied(self):
        self.client.force_login(self.teacher)
        self.assertEqual(self.client.post(self.url,{'date':(self.day+timedelta(days=7)).isoformat()}).status_code,400)
    def test_invalid_status(self):
        self.client.force_login(self.teacher)
        r=self.client.post(self.url,{'date':self.day.isoformat(),f'status_{self.enrollment.pk}':'bogus'})
        self.assertEqual(r.status_code,200);self.assertFalse(Attendance.objects.exists())
