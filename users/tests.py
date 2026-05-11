# users/tests.py

from django.test import TestCase
from users.models import User


class UserRidePermissionTest(TestCase):

    def test_rider_with_verified_license_can_ride(self):
        user = User.objects.create(
            email="test1@test.com",
            password="1234",
            name="라이더",
            phone_number="01012345678",
            role="rider",
            is_license_verified=True
        )
        self.assertTrue(user.can_ride_scooter())

    def test_rider_without_license_cannot_ride(self):
        user = User.objects.create(
            email="test2@test.com",
            password="1234",
            name="미인증",
            phone_number="01012345679",
            role="rider",
            is_license_verified=False
        )
        self.assertFalse(user.can_ride_scooter())

    def test_admin_cannot_ride(self):
        user = User.objects.create(
            email="admin@test.com",
            password="1234",
            name="관리자",
            phone_number="01000000000",
            role="admin",
            is_license_verified=True
        )
        self.assertFalse(user.can_ride_scooter())
