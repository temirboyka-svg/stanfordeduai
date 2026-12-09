from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User

from .models import UserProfile, ClassSchedule
from .services.schedule_service import generate_schedule_assignments


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):

    if created:

        UserProfile.objects.create(
            user=instance
        )


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):

    if hasattr(instance, "userprofile"):

        instance.userprofile.save()


@receiver(post_save, sender=ClassSchedule)
def generate_schedule_tasks(sender, instance, created, **kwargs):
    generate_schedule_assignments(instance)