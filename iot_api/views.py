
# iot_api/views.py
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from rest_framework import viewsets
from rest_framework.permissions import AllowAny
# from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.db import connection, transaction  # 👈 transaction add karein


from .models import (
    MasterDevice, DeviceReadingLog, DeviceAlarmLog, 
    MasterOrganization, MasterParameter, MasterSensor,
    CompassDates, SeUser, SensorParameterLink, DeviceSensorLink, DeviceAlarmCallLog , MasterUOM , MasterCentre , MasterRole , CentreOrganizationLink , MasterUser, UserOrganizationCentreLink,MasterNotificationTime , DeviceCategory ,MasterSubscriptionInfo , Master_Plan_Type, SubscriptionHistory,DeviceStatusAlarmLog ,EmailReportLog
)
from .serializers import (
    MasterDeviceSerializer, DeviceReadingLogSerializer, DeviceAlarmLogSerializer,
    MasterOrganizationSerializer, MasterParameterSerializer, MasterSensorSerializer,
    CompassDatesSerializer, SeUserSerializer, SensorParameterLinkSerializer,
    DeviceSensorLinkSerializer, DeviceAlarmCallLogSerializer , MasterUOMSerializer , MasterCentreSerializer , MasterRoleSerializer , CentreOrganizationLinkSerializer,MasterUserSerializer,UserOrganizationCentreLinkSerializer,MasterNotificationTimeSerializer , DeviceCategorySerializer , MasterSubscriptionInfoSerializer , Master_PlanTypeSerializer,Subscription_HistorySerializer,DeviceStatusAlarmLogSerializer ,EmailReportLogSerializer
)

from django.contrib import messages
from django.db import connection


from datetime import date

# -------------------------
# Login View
# -------------------------
def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT USER_ID, USERNAME, ROLE_ID, VALIDITY_END 
                FROM master_user 
                WHERE USERNAME=%s AND PASSWORD=%s
            """, [username, password])
            row = cursor.fetchone()

        if row:
            user_id, username, role, validity_end = row
            today = date.today()

            # 🛑 Non-admin users ke liye master_user ki VALIDITY_END check
            if role != 1 and validity_end:
                if validity_end < today:
                    messages.error(request, "Access Denied: Your account validity has expired. Please contact fertisensellp to renew.")
                    return render(request, "login.html")

            # ✅ Store details in session & redirect
            request.session["user_id"] = user_id
            request.session["username"] = username
            request.session["role"] = role

            if role == 1:
                return redirect("dashboard")
            else:
                return redirect("user")
        else:
            messages.error(request, "Invalid username or password")
    
    return render(request, "login.html")

# -------------------------
# Logout View
# -------------------------
def logout_view(request):
    logout(request)
    return redirect('login')

def user_dashboard(request):
    return render(request, "user_dashboard.html")

# -------------------------
# Dashboard View
# -------------------------
# @login_required
def dashboard_view(request):
    role = request.session.get("role")
    if not role:  # agar login nahi hai
        return redirect("login")
    if role != 1:  # agar admin nahi hai
        return redirect("user")  # user dashboard

    context = {
        'devices_count': MasterDevice.objects.count(),
        'readings_count': DeviceReadingLog.objects.count(),
        'alarms_count': DeviceAlarmLog.objects.count(),
        'organizations_count': MasterOrganization.objects.count(),
        'parameters_count': MasterParameter.objects.count(),
        'sensors_count': MasterSensor.objects.count(),
        'compass_count': CompassDates.objects.count(),
        'users_count': SeUser.objects.count(),
        'sensor_links_count': SensorParameterLink.objects.count(),
        'device_links_count': DeviceSensorLink.objects.count(),
        'alarm_calls_count': DeviceAlarmCallLog.objects.count(),
        'uom_count': MasterUOM.objects.count(),
        'centre_count': MasterCentre.objects.count(),
        'role_count' : MasterRole.objects.count(),
        'centre_links_count': CentreOrganizationLink.objects.count(),
        'master_user_count' : MasterUser.objects.count(),
        'user_organization_centre_link_count': UserOrganizationCentreLink.objects.count(),
        'device_category': DeviceCategory.objects.count(),
        'master_subcriptioninfo': MasterSubscriptionInfo.objects.count(),
        'plan_type': Master_Plan_Type.objects.count(),
        'subscription_history': SubscriptionHistory.objects.count(),
        'devicestatusalarmlog' : DeviceStatusAlarmLog.objects.count(),
        'emailreportlog' : EmailReportLog.objects.count(),

    }
    return render(request, 'dashboard.html', context)

# -------------------------
# SMS Test View
# -------------------------
# def some_iot_alert_view(request):
#     try:
#         sms_sid = send_sms('+917355383021', 'Alert! IoT device reading high.')
#         return HttpResponse(f"SMS sent successfully! SID: {sms_sid}")
#     except Exception as e:
#         return HttpResponse(f"Failed to send SMS: {e}")

# -------------------------
# DRF ViewSets for all models
# -------------------------
# Agar file ke top par datetime import nahi hai, toh top par ye line daal dena:
# from datetime import datetime

class MasterDeviceViewSet(viewsets.ModelViewSet):
    queryset = MasterDevice.objects.all()
    serializer_class = MasterDeviceSerializer

    def perform_create(self, serializer):
        # 1. Pehle device DB mein save karo taaki usko ID mil jaye
        device = serializer.save()
        
        # 2. Date aur ID se Serial Number banao (Format: 01102634)
        date_str = datetime.now().strftime("%d%m%y")
        
        # 👇 NAYA LOGIC: Bina 'S/N:' aur bina dash '-' ke
        device.DEVICE_SERIAL_NO = f"{date_str}{device.DEVICE_ID}"
        device.save()
        
class DeviceReadingLogViewSet(viewsets.ModelViewSet):
    queryset = DeviceReadingLog.objects.all()
    serializer_class = DeviceReadingLogSerializer

    def get_queryset(self):
        queryset = DeviceReadingLog.objects.all()

        user_id = self.request.query_params.get("user_id")
        device_id = self.request.query_params.get("device_id")

        if user_id:
            queryset = queryset.filter(DEVICE_ID__USER_ID=user_id)

        if device_id:
            from datetime import date
            today = date.today()
            
            # LATEST subscription nikalo
            active_sub = SubscriptionHistory.objects.filter(
                Device_ID=device_id
            ).order_by('-Subcription_End_date', '-Subscription_Start_date').first()
            
            # 👇 NAYA LOGIC: Agar Subscription_ID 3 (Device Only) YA Plan_ID 2 (Lifetime) hai, toh empty list bhejo
            if active_sub and (active_sub.Subscription_ID == 3 or active_sub.Plan_ID == 2):
                return DeviceReadingLog.objects.none() 

            queryset = queryset.filter(DEVICE_ID=device_id)

        return queryset.order_by("-READING_DATE", "-READING_TIME")

class DeviceAlarmLogViewSet(viewsets.ModelViewSet):
    queryset = DeviceAlarmLog.objects.all()
    serializer_class = DeviceAlarmLogSerializer

class MasterOrganizationViewSet(viewsets.ModelViewSet):
    queryset = MasterOrganization.objects.all()
    serializer_class = MasterOrganizationSerializer
    permission_classes = [AllowAny]   # 👈 yeh add karo

class MasterParameterViewSet(viewsets.ModelViewSet):
    queryset = MasterParameter.objects.all()
    serializer_class = MasterParameterSerializer

class MasterSensorViewSet(viewsets.ModelViewSet):
    queryset = MasterSensor.objects.all()
    serializer_class = MasterSensorSerializer

class CompassDatesViewSet(viewsets.ModelViewSet):
    queryset = CompassDates.objects.all()
    serializer_class = CompassDatesSerializer

class SeUserViewSet(viewsets.ModelViewSet):
    queryset = SeUser.objects.all()
    serializer_class = SeUserSerializer

class SensorParameterLinkViewSet(viewsets.ModelViewSet):
    queryset = SensorParameterLink.objects.all()
    serializer_class = SensorParameterLinkSerializer

class DeviceSensorLinkViewSet(viewsets.ModelViewSet):
    queryset = DeviceSensorLink.objects.all()
    serializer_class = DeviceSensorLinkSerializer

class DeviceAlarmCallLogViewSet(viewsets.ModelViewSet):
    queryset = DeviceAlarmCallLog.objects.all()
    serializer_class = DeviceAlarmCallLogSerializer

class MasterUOMViewSet(viewsets.ModelViewSet):
    queryset = MasterUOM.objects.all()
    serializer_class = MasterUOMSerializer

class MasterCentreViewSet(viewsets.ModelViewSet):
    queryset = MasterCentre.objects.all()
    serializer_class = MasterCentreSerializer

class MasterRoleViewSet(viewsets.ModelViewSet):
    queryset = MasterRole.objects.all()
    serializer_class = MasterRoleSerializer

class CentreOrganizationLinkViewSet(viewsets.ModelViewSet):
    queryset = CentreOrganizationLink.objects.all()
    serializer_class = CentreOrganizationLinkSerializer

class MasterUserViewSet(viewsets.ModelViewSet):
    queryset = MasterUser.objects.all()
    serializer_class = MasterUserSerializer

class UserOrganizationCentreLinkViewSet(viewsets.ModelViewSet):
    queryset = UserOrganizationCentreLink.objects.all()
    serializer_class = UserOrganizationCentreLinkSerializer

class MasterNotificationTimeViewSet(viewsets.ModelViewSet):
    queryset = MasterNotificationTime.objects.all()
    serializer_class = MasterNotificationTimeSerializer

class DeviceCategoryViewSet(viewsets.ModelViewSet):
    queryset = DeviceCategory.objects.all()
    serializer_class = DeviceCategorySerializer

class MasterSubscriptionInfoViewSet(viewsets.ModelViewSet):
    queryset = MasterSubscriptionInfo.objects.all()
    serializer_class = MasterSubscriptionInfoSerializer

class MasterPlanTypeViewSet(viewsets.ModelViewSet):
    queryset = Master_Plan_Type.objects.all()
    serializer_class = Master_PlanTypeSerializer

class Subscription_HistoryViewSet(viewsets.ModelViewSet):
    queryset = SubscriptionHistory.objects.all()
    serializer_class = Subscription_HistorySerializer

class DeviceStatusAlarmLogViewSet(viewsets.ModelViewSet):
    queryset = DeviceStatusAlarmLog.objects.all()
    serializer_class = DeviceStatusAlarmLogSerializer

class EmailReportLogViewSet(viewsets.ModelViewSet):
    queryset = EmailReportLog.objects.all()
    serializer_class = EmailReportLogSerializer

# -------------------------
# Extra Simple APIs for JS
# -------------------------
@api_view(["GET"])
@permission_classes([AllowAny])
def current_user_api(request):
    """Return currently logged in user from session"""
    user_id = request.session.get("user_id")
    username = request.session.get("username")
    role = request.session.get("role")

    if not user_id:
        return Response({"error": "Not logged in"}, status=401)

    return Response({
        "USER_ID": user_id,
        "USERNAME": username,
        "ROLE_ID": role,
    })

@api_view(["GET"])
@permission_classes([AllowAny])
def user_org_centre_api(request):
    """
    Return logged-in user's Organization & Centre mapping
    SESSION BASED (FINAL)
    """

    user_id = request.session.get("user_id")

    if not user_id:
        return Response(
            {"detail": "Not logged in"},
            status=401
        )

    links = UserOrganizationCentreLink.objects.filter(
        USER_ID_id=user_id
    )

    serializer = UserOrganizationCentreLinkSerializer(links, many=True)
    return Response(serializer.data)


# @api_view(["GET"])
# @permission_classes([AllowAny])
# def user_org_centre_api(request):
#     """
#     Return user's Organization and Centre mapping
#     SAFE VERSION — undefined / empty handle karega
#     """

#     user_id = request.GET.get("USER_ID")

#     # 🔒 SAFETY NET (MOST IMPORTANT)
#     if not user_id or user_id == "undefined":
#         return Response(
#             {"error": "Invalid or missing USER_ID"},
#             status=400
#         )

#     try:
#         user_id = int(user_id)
#     except ValueError:
#         return Response(
#             {"error": "USER_ID must be a number"},
#             status=400
#         )

#     links = UserOrganizationCentreLink.objects.filter(USER_ID=user_id)
#     serializer = UserOrganizationCentreLinkSerializer(links, many=True)
#     return Response(serializer.data)


# from datetime import date
# from rest_framework.decorators import api_view
# from rest_framework.response import Response
# from .models import SubscriptionHistory, MasterDevice  # import models as needed

# from datetime import date
# from rest_framework.decorators import api_view
# from rest_framework.response import Response
# from .models import SubscriptionHistory, MasterSubscriptionInfo

# @api_view(['GET'])
# def devicecheck(request):
#     today = date.today()
#     results = []

#     subscriptions = SubscriptionHistory.objects.all()

#     for sub in subscriptions:
#         # ✅ Fetch Plan Type Name
#         plan = Master_Plan_Type.objects.filter(Plan_ID=sub.Plan_ID).first()
#         plan_name = plan.Plan_Name if plan else "Unknown Plan"

#         # ✅ Append only required fields
#         results.append({
#             "Device_ID": sub.Device_ID,
#             "Plan_Type": plan_name,
#             "Subcription_End_Date": sub.Subcription_End_date.strftime("%Y-%m-%d") if sub.Subcription_End_date else None
#         })

#     return Response({
#         "date_checked": today.strftime("%Y-%m-%d"),
#         "devices": results,
#         "total_count": len(results)
#     })


from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from .models import MasterDevice, MasterSubscriptionInfo, Master_Plan_Type, SubscriptionHistory
from datetime import date



@api_view(['GET'])
@permission_classes([AllowAny])
def devicecheck(request, device_id):
    device = MasterDevice.objects.filter(DEVICE_ID=device_id).first()

    if not device:
        return Response({
            "device_id": device_id,
            "exists": False,
            "plan_type": None,
            "valid_till": None,
            "status": "Device Not Found"
        }, status=200)

    today = date.today()

    # 👇 LATEST subscription nikalo
    sub = SubscriptionHistory.objects.filter(Device_ID=device_id).order_by('-Subcription_End_date', '-Subscription_Start_date').first()

    # 1️⃣ Agar kabhi koi subscription assign hi nahi hui
    if not sub:
        return Response({
            "device_id": device_id,
            "exists": True,
            "plan_type": None,
            "valid_till": None,
            "status": "No Subscription"
        })

    # 2️⃣ Agar 'Device Only' (Subscription_ID == 3) ya 'Lifetime' (Plan_ID == 2) hai
    if sub.Subscription_ID == 3 or sub.Plan_ID == 2:
        is_lifetime = (sub.Plan_ID == 2)
        return Response({
            "device_id": device_id,
            "exists": True,
            "plan_type": "Lifetime" if is_lifetime else None,
            "valid_till": sub.Subcription_End_date.strftime("%Y-%m-%d") if sub.Subcription_End_date else None,
            "status": "Lifetime" if is_lifetime else "No Subscription",
            "show_readings": False
        })

    # 3️⃣ Agar Data Logging wala plan hai (Check Active / Future / Expired)
    plan = Master_Plan_Type.objects.filter(Plan_ID=sub.Plan_ID).first()
    
    if today < sub.Subscription_Start_date:
        status_val = "Future"
    elif sub.Subcription_End_date and today > sub.Subcription_End_date:
        status_val = "Expired"
    else:
        status_val = "Active"

    return Response({
        "device_id": device_id,
        "exists": True,
        "plan_type": plan.Plan_Name if plan else "Unknown",
        "valid_till": sub.Subcription_End_date.strftime("%Y-%m-%d") if sub.Subcription_End_date else None,
        "status": status_val,
        "show_readings": True
    })


# ================================
# Twilio Call Status Webhook
# ================================
from django.views.decorators.csrf import csrf_exempt
from django.http import HttpResponse
from django.utils import timezone

@csrf_exempt
def twilio_call_status(request):
    if request.method != "POST":
        return HttpResponse("Method Not Allowed", status=405)

    call_sid = request.POST.get("CallSid")
    status = request.POST.get("CallStatus")

    if not call_sid:
        return HttpResponse("Missing CallSid", status=400)

    if status == "completed":
        new_status = 1  # COMPLETED
    elif status in ("no-answer", "busy", "canceled"):
        new_status = 3  # NO ANSWER
    elif status == "failed":
        new_status = 2  # FAILED
    else:
        return HttpResponse(f"Ignored status: {status}")

    DeviceAlarmCallLog.objects.filter(
        CALL_SID=call_sid,
        CALL_STATUS=0
    ).update(
        CALL_STATUS=new_status,
        LST_UPD_DT=timezone.now()
    )

    return HttpResponse("OK")

# ================================
# HARDWARE PAYMENT STATUS API
# ================================

from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import MasterDevice


@api_view(['GET'])
def hardware_payment_status_api(request):

    device_id = request.GET.get("device_id")

    # ❌ device_id missing
    if not device_id:
        return Response({
            "status": 0
        })

    try:

        device = MasterDevice.objects.get(
            DEVICE_ID=device_id
        )

        return Response({

            "status": 1,

            "device_id": device.DEVICE_ID,

            # 0 = payment pending
            # 1 = payment done
            "hardware_payment_done": device.IS_HARDWARE_PAYMENT_DONE

        })

    except MasterDevice.DoesNotExist:

        return Response({

            "status": 0

        })


from datetime import date

@api_view(['GET'])
@permission_classes([AllowAny])
def user_subscription_status_api(request):
    user_id = request.session.get("user_id")
    if not user_id:
        return Response({"error": "Not logged in"}, status=401)

    try:
        user = MasterUser.objects.filter(USER_ID=user_id).first()
        if not user or not user.VALIDITY_END:
            return Response({"expiring_soon": False, "remaining_days": None})

        today = date.today()
        end_date = user.VALIDITY_END
        
        min_remaining_days = 9999
        if end_date >= today:
            delta = (end_date - today).days
            min_remaining_days = delta

        expiring_soon = 1 <= min_remaining_days <= 5 if min_remaining_days != 9999 else False

        return Response({
            "expiring_soon": expiring_soon,
            "remaining_days": min_remaining_days if min_remaining_days != 9999 else None
        })
    except Exception as e:
        return Response({"error": str(e)}, status=500)

# =========================================================
# NEW API: Add Reading by MAC ID (Mass Production Ready)
# =========================================================
from rest_framework.views import APIView
from rest_framework import status
from datetime import datetime
from .serializers import MacIdReadingSerializer 
# Models already upar imported hain 

class AddReadingByMacIdView(APIView):
    permission_classes = [AllowAny]
    serializer_class = MacIdReadingSerializer  

    def get(self, request, *args, **kwargs):
        return Response({"message": "Form is ready. Please enter data and click POST."})

    def post(self, request, *args, **kwargs):
        serializer = self.serializer_class(data=request.data)
        
        if serializer.is_valid():
            mac_id = serializer.validated_data.get('DEVICE_MACID')
            param_id = serializer.validated_data.get('PARAMETER_ID')
            reading_val = serializer.validated_data.get('READING')
            reading_date = serializer.validated_data.get('READING_DATE', date.today())
            reading_time = serializer.validated_data.get('READING_TIME', datetime.now().time())

            device = MasterDevice.objects.filter(DEVICE_MACID=mac_id).first()
            
            if param_id in [10, 11, 12]:      
                device_keyword = "voc_2.0"
                category_id = 5               
            elif param_id == 1:               
                device_keyword = "refri"
                category_id = 1               
            elif param_id == 3:               
                device_keyword = "cryo"
                category_id = 2               
            elif param_id in [4, 8, 9]:       
                device_keyword = "incubator"
                category_id = 3               
            else:
                device_keyword = "voc_2.0"    
                category_id = 5

            is_voc = category_id in [4, 5]
            if device and device.CATEGORY_ID in [4, 5]:
                is_voc = True

            if not device:
                default_org_id = 2
                default_centre_id = 3
                org = MasterOrganization.objects.filter(ORGANIZATION_ID=default_org_id).first()
                org_name = org.ORGANIZATION_NAME.strip().replace(" ", "") if org else "Org"

                current_count = MasterDevice.objects.filter(ORGANIZATION_ID=default_org_id).count()
                next_count = current_count + 1
                auto_name = f"{org_name}{next_count}_{device_keyword}"
                
                # SMART AUTO-REGISTRATION block ke andar...
                device = MasterDevice.objects.create(
                    DEVICE_MACID=mac_id,
                    DEVICE_NAME=auto_name,
                    DEVICE_STATUS=1,
                    IS_HARDWARE_PAYMENT_DONE=1,
                    CATEGORY_ID=category_id,
                    ORGANIZATION_ID=default_org_id,
                    CENTRE_ID=default_centre_id
                )

                # Date lock aur Serial No generate (Bina Dash ke)
                date_str = datetime.now().strftime("%d%m%y")
                
                # 👇 NAYA LOGIC: Bina 'S/N:' aur bina dash '-' ke
                device.DEVICE_SERIAL_NO = f"{date_str}{device.DEVICE_ID}"
                device.save()
                
                if not is_voc:
                    from datetime import timedelta
                    today = date.today()
                    SubscriptionHistory.objects.create(
                        Device_ID=device.DEVICE_ID,      
                        Subscription_ID=2,               
                        Plan_ID=1,                       
                        Subscription_Start_date=today,
                        Subcription_End_date=today + timedelta(days=365), 
                        Payment_Date=today,              
                        Status="Active"
                    )
            
            device_sensors = DeviceSensorLink.objects.filter(DEVICE_ID=device.DEVICE_ID).values_list('SENSOR_ID', flat=True)
            if not device_sensors:
                return Response({"status": 0, "error": "No Sensors linked to this Device"}, status=status.HTTP_404_NOT_FOUND)
            
            sensor_param = SensorParameterLink.objects.filter(SENSOR_ID__in=device_sensors, PARAMETER_ID=param_id).first()
            if not sensor_param:
                return Response({
                    "status": 0, 
                    "error": f"Parameter ID {param_id} is not linked to any sensor on this device."
                }, status=status.HTTP_404_NOT_FOUND)

                    # 👇 NAYA LOGIC: Check for 'Device only' (3), 'Lifetime' (2), OR 'Expired / No Subscription'
            is_device_only_or_lifetime = False
            is_expired_or_no_sub = False
            today = date.today()

            active_sub = SubscriptionHistory.objects.filter(
                Device_ID=device.DEVICE_ID
            ).order_by('-Subcription_End_date', '-Subscription_Start_date').first()
            
            if not active_sub:
                is_expired_or_no_sub = True
            elif active_sub.Subscription_ID == 3 or active_sub.Plan_ID == 2:
                is_device_only_or_lifetime = True
            elif active_sub.Subcription_End_date and today > active_sub.Subcription_End_date:
                is_expired_or_no_sub = True
            elif active_sub.Subscription_Start_date and today < active_sub.Subscription_Start_date:
                is_expired_or_no_sub = True  # Future plan abhi start nahi hua

            # 🚀 VIP LOGIC: Agar VOC NAHI hai, 'Device Only/Lifetime' NAHI hai, AUR Subscription ACTIVE hai, tabhi save hoga!
            if not is_voc and not is_device_only_or_lifetime and not is_expired_or_no_sub:
                DeviceReadingLog.objects.create(
                    DEVICE_ID=device.DEVICE_ID, 
                    SENSOR_ID=sensor_param.SENSOR_ID, 
                    PARAMETER_ID=param_id, 
                    READING=reading_val,
                    READING_DATE=reading_date,
                    READING_TIME=reading_time,
                    ORGANIZATION_ID=device.ORGANIZATION_ID,
                    CENTRE_ID=device.CENTRE_ID
                )
                msg = "Reading saved successfully! Device auto-registered if it was new."
            elif is_device_only_or_lifetime:
                msg = "Device is on 'Device only' or 'Lifetime' plan. Reading data ignored and not saved to DB."
            elif is_expired_or_no_sub:
                msg = "Subscription expired or not active. Reading data ignored and not saved to DB."
            else:
                msg = "VOC hardware connected! Device registered but Reading & Subscription intentionally skipped."


            return Response({
                "status": 1,
                "message": msg,
                "derived_data": {
                    "MAC_ID": mac_id,
                    "AUTOMATIC_DEVICE_NAME": device.DEVICE_NAME,
                    "AUTOMATIC_DEVICE_ID": device.DEVICE_ID,
                    "AUTOMATIC_SENSOR_ID": sensor_param.SENSOR_ID,
                    "PARAMETER_ID": param_id,
                    "READING": reading_val
                }
            }, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# =========================================================
# NEW APIs FOR MAC ID: Hardware Payment & Subscription Check
# =========================================================

@api_view(['GET'])
@permission_classes([AllowAny])
def hardware_payment_status_mac_api(request):
    mac_id = request.GET.get("mac_id")
    if not mac_id:
        return Response({"status": 0, "message": "mac_id parameter is missing"})

    device = MasterDevice.objects.filter(DEVICE_MACID=mac_id).first()

    if not device:
        # 🚀 VIP PASS: Agar device naya hai, toh hardware ko block mat karo, use '1' bhej do!
        return Response({
            "status": 1,
            "mac_id": mac_id,
            "hardware_payment_done": 1
        })

    return Response({
        "status": 1,
        "mac_id": device.DEVICE_MACID,
        "device_id": device.DEVICE_ID,
        "hardware_payment_done": device.IS_HARDWARE_PAYMENT_DONE 
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def devicecheck_mac(request):
    mac_id = request.GET.get("mac_id")
    if not mac_id:
        return Response({"status": 0, "message": "mac_id parameter is missing"})

    device = MasterDevice.objects.filter(DEVICE_MACID=mac_id).first()

    if not device:
        return Response({
            "mac_id": mac_id,
            "exists": True, 
            "plan_type": "Auto-Trial",
            "valid_till": "2099-12-31",
            "status": "Active"
        }, status=200)

    if device.CATEGORY_ID in [4, 5]:
        return Response({
            "mac_id": mac_id,
            "device_id": device.DEVICE_ID,
            "exists": True,
            "plan_type": "VOC-Bypass",
            "valid_till": "2099-12-31",
            "status": "Active"
        }, status=200)

    device_id = device.DEVICE_ID
    today = date.today()

    # 👇 LATEST subscription nikalo
    sub = SubscriptionHistory.objects.filter(Device_ID=device_id).order_by('-Subcription_End_date', '-Subscription_Start_date').first()

    # 1️⃣ Agar kabhi koi subscription assign hi nahi hui
    if not sub:
        return Response({
            "mac_id": mac_id,
            "device_id": device_id,
            "exists": True,
            "plan_type": None,
            "valid_till": None,
            "status": "No Subscription"
        })

    # 2️⃣ Agar 'Device Only' (Subscription_ID == 3) ya 'Lifetime' (Plan_ID == 2) hai
    if sub.Subscription_ID == 3 or sub.Plan_ID == 2:
        is_lifetime = (sub.Plan_ID == 2)
        return Response({
            "mac_id": mac_id,
            "device_id": device_id,
            "exists": True,
            "plan_type": "Lifetime" if is_lifetime else None,
            "valid_till": sub.Subcription_End_date.strftime("%Y-%m-%d") if sub.Subcription_End_date else None,
            "status": "Lifetime" if is_lifetime else "No Subscription",
            "show_readings": False
        })

    # 3️⃣ Agar Data Logging wala plan hai (Check Active / Future / Expired)
    plan = Master_Plan_Type.objects.filter(Plan_ID=sub.Plan_ID).first()
    
    if today < sub.Subscription_Start_date:
        status_val = "Future"
    elif sub.Subcription_End_date and today > sub.Subcription_End_date:
        status_val = "Expired"
    else:
        status_val = "Active"

    return Response({
        "mac_id": mac_id,
        "device_id": device_id,
        "exists": True,
        "plan_type": plan.Plan_Name if plan else "Unknown",
        "valid_till": sub.Subcription_End_date.strftime("%Y-%m-%d") if sub.Subcription_End_date else None,
        "status": status_val,
        "show_readings": True
    })
