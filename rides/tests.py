from django.test import TestCase
from users.models import User
from scooters.models import Kickboard
from rides.services import start_ride_session, end_ride_session
from rides.models import RideSession


class RideSessionTest(TestCase):

    def setUp(self):
        self.user = User.objects.create(
            email="test@ride.com",
            password="1234",
            name="라이더",
            phone_number="01012345678",
            role="rider",
            is_license_verified=True,
        )

        self.kickboard = Kickboard.objects.create(
            kickboard_id="KB-001",
            status="idle",
            battery_level=90,
        )

    def test_start_ride_session_success(self):
        ride = start_ride_session(
            user=self.user,
            kickboard=self.kickboard,
            lat=37.5665,
            lng=126.9780,
        )

        self.assertTrue(ride.is_active)
        self.assertEqual(RideSession.objects.count(), 1)
        self.kickboard.refresh_from_db()
        self.assertTrue(self.kickboard.status)

    def test_end_ride_session_success(self):
        ride = start_ride_session(
            user=self.user,
            kickboard=self.kickboard,
            lat=37.5665,
            lng=126.9780,
        )

        end_ride_session(
            ride=ride,
            lat=37.5650,
            lng=126.9770,
            distance=1.25,
        )

        ride.refresh_from_db()
        self.assertFalse(ride.is_active)
        self.assertEqual(float(ride.total_distance), 1.25)
