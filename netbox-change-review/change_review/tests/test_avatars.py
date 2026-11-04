from django.contrib.auth import get_user_model
from django.test import TestCase

from ..avatars import avatar_for

User = get_user_model()


class AvatarForTestCase(TestCase):

    def test_initials_from_first_and_last_name(self):
        user = User.objects.create_user(username='jdoe', first_name='Jane', last_name='Doe')
        self.assertEqual(avatar_for(user)['initials'], 'JD')

    def test_initials_fall_back_to_username(self):
        user = User.objects.create_user(username='testuser')
        self.assertEqual(avatar_for(user)['initials'], 'TE')

    def test_color_is_stable_across_calls(self):
        user = User.objects.create_user(username='stable')
        self.assertEqual(avatar_for(user)['color'], avatar_for(user)['color'])

    def test_color_is_a_hex_string(self):
        user = User.objects.create_user(username='colorcheck')
        self.assertRegex(avatar_for(user)['color'], r'^#[0-9a-f]{6}$')
