from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.core.validators import MaxValueValidator

class Course(models.Model):
    name=models.CharField('Название',max_length=150,unique=True)
    active=models.BooleanField('Активен',default=True)
    class Meta:
        ordering=['name']
        verbose_name='Курс'
        verbose_name_plural='Курсы'
    def __str__(self): return self.name

class Student(models.Model):
    name=models.CharField('Имя и фамилия',max_length=160)
    active=models.BooleanField('Активен',default=True)
    class Meta:
        ordering=['name','pk']
        verbose_name='Ученик'
        verbose_name_plural='Ученики'
    def __str__(self): return self.name

class StudyGroup(models.Model):
    name=models.CharField('Название группы',max_length=120)
    course=models.ForeignKey(Course,on_delete=models.PROTECT,related_name='groups',verbose_name='Курс')
    teachers=models.ManyToManyField(settings.AUTH_USER_MODEL,related_name='teaching_groups',verbose_name='Преподаватели',blank=True)
    active=models.BooleanField('Активна',default=True)
    class Meta:
        ordering=['name','pk']
        verbose_name='Группа'
        verbose_name_plural='Группы'
    def __str__(self): return f'{self.course}: {self.name}'

class Schedule(models.Model):
    WEEKDAYS=[(0,'Понедельник'),(1,'Вторник'),(2,'Среда'),(3,'Четверг'),(4,'Пятница'),(5,'Суббота'),(6,'Воскресенье')]
    group=models.ForeignKey(StudyGroup,on_delete=models.CASCADE,related_name='schedule',verbose_name='Группа')
    weekday=models.PositiveSmallIntegerField('День недели',choices=WEEKDAYS,validators=[MaxValueValidator(6)])
    time=models.TimeField('Время начала',null=True,blank=True)
    class Meta:
        ordering=['weekday']
        constraints=[models.UniqueConstraint(fields=['group','weekday'],name='unique_group_weekday')]
        verbose_name='День занятий'
        verbose_name_plural='Расписание'
    def __str__(self): return self.get_weekday_display()

class Enrollment(models.Model):
    group=models.ForeignKey(StudyGroup,on_delete=models.PROTECT,related_name='enrollments',verbose_name='Группа')
    student=models.ForeignKey(Student,on_delete=models.PROTECT,related_name='enrollments',verbose_name='Ученик')
    joined_on=models.DateField('Дата начала')
    left_on=models.DateField('Последний день обучения',null=True,blank=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['group','student'],name='unique_student_group'),models.CheckConstraint(condition=models.Q(left_on__isnull=True)|models.Q(left_on__gte=models.F('joined_on')),name='valid_enrollment_dates')]
        verbose_name='Зачисление'
        verbose_name_plural='Зачисления'
    def clean(self):
        if self.left_on and self.joined_on and self.left_on<self.joined_on:
            raise ValidationError({'left_on':'Дата окончания не может быть раньше начала.'})
    def __str__(self): return f'{self.student} / {self.group}'

class Lesson(models.Model):
    group=models.ForeignKey(StudyGroup,on_delete=models.PROTECT,related_name='lessons',verbose_name='Группа')
    date=models.DateField('Дата урока')
    topic=models.CharField('Тема',max_length=200,blank=True)
    homework=models.TextField('Домашнее задание',max_length=2000,blank=True)
    class Meta:
        ordering=['-date']
        constraints=[models.UniqueConstraint(fields=['group','date'],name='unique_group_lesson_date')]
        verbose_name='Урок'
        verbose_name_plural='Уроки'
    def __str__(self): return f'{self.group} / {self.date}'

class Attendance(models.Model):
    class Status(models.TextChoices):
        UNMARKED='unmarked','Не отмечен'
        WAS='was','Was — был'
        WASNT='wasnt',"Wasn't — не был"
        LATE='late','Опоздал'
        EXCUSED='excused','Уважительная причина'
    lesson=models.ForeignKey(Lesson,on_delete=models.PROTECT,related_name='marks',verbose_name='Урок')
    enrollment=models.ForeignKey(Enrollment,on_delete=models.PROTECT,related_name='marks',verbose_name='Зачисление')
    status=models.CharField('Посещаемость',max_length=12,choices=Status.choices,default=Status.UNMARKED)
    marked_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True,related_name='attendance_marks',verbose_name='Кто отметил')
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['lesson','enrollment'],name='unique_lesson_enrollment')]
        verbose_name='Отметка'
        verbose_name_plural='Посещаемость'
    def clean(self):
        if self.lesson_id and self.enrollment_id and self.lesson.group_id!=self.enrollment.group_id:
            raise ValidationError('Ученик и урок должны относиться к одной группе.')
