from django.contrib import admin
from .models import Course,Student,StudyGroup,Schedule,Enrollment,Lesson,Attendance

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display=('name','active')
    search_fields=('name',)
@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display=('name','active')
    search_fields=('name',)
    list_filter=('active',)
class ScheduleInline(admin.TabularInline):
    model=Schedule
    extra=3
class EnrollmentInline(admin.TabularInline):
    model=Enrollment
    autocomplete_fields=('student',)
    extra=1
@admin.register(StudyGroup)
class GroupAdmin(admin.ModelAdmin):
    list_display=('name','course','active')
    list_filter=('course','active')
    search_fields=('name','course__name')
    filter_horizontal=('teachers',)
    inlines=(ScheduleInline,EnrollmentInline)
@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display=('student','group','joined_on','left_on')
    search_fields=('student__name','group__name')
    list_filter=('group',)
    autocomplete_fields=('student','group')
    readonly_fields=()
    def get_readonly_fields(self,request,obj=None):
        return ('student','group') if obj and obj.marks.exists() else ()
@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display=('group','date','topic')
    list_filter=('group','date')
    search_fields=('topic','group__name')
    def get_readonly_fields(self,request,obj=None):
        return ('group','date') if obj and obj.marks.exists() else ()
@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display=('enrollment','lesson','status','marked_by','updated_at')
    list_filter=('status','lesson__group','lesson__date')
    search_fields=('enrollment__student__name',)
    def has_add_permission(self,request): return False
    def has_change_permission(self,request,obj=None): return False
    def has_delete_permission(self,request,obj=None): return False
