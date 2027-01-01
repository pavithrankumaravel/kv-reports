from django.http import Http404, QueryDict
from django.db import DatabaseError, connections, transaction
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from decimal import Decimal, ROUND_HALF_UP
from datetime import timedelta
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from kvGPCApp import views as gpc_views
from kvGSNApp import views as gsn_views
from kvTKGApp import views as tkg_views
from . import views as shared_views
from .serializers import (
    AdminTimeSheetDeleteSerializer,
    AdminTimeSheetUpdateSerializer,
    AasariNonTaggedFilterSerializer,
    AasariNonTaggedInputSerializer,
    AasariNonTaggedRecordSerializer,
    AasariNonTaggedConsolidatedFilterSerializer,
    CoinDollarNonTaggedFilterSerializer,
    CoinDollarNonTaggedInputSerializer,
    CoinDollarNonTaggedRecordSerializer,
    EmployeeTimeSheetInputSerializer,
    EstimateDateRangeSerializer,
    GoldEstimateReportFilterSerializer,
    GoldEstimateInputSerializer,
    GoldEstimateMultipleInputSerializer,
    GoldEstimateRecordSerializer,
    NonTaggedInputSerializer,
    NonTaggedReportFilterSerializer,
    NonTaggedRecordSerializer,
    ReportIndexSerializer,
    ReportPayloadSerializer,
    SilverEstimateInputSerializer,
    SilverEstimateRecordSerializer,
)

def _copy_validated_data_to_post(request, validated_data, extra=None):
    post_data = QueryDict("", mutable=True)
    for key, value in validated_data.items():
        if hasattr(value, "isoformat"):
            value = value.isoformat()
        post_data[key] = str(value)
    for key, value in (extra or {}).items():
        post_data[key] = str(value)
    request._request.POST = post_data


def _gold_estimate_less_values(values):
    owner_less_amount = (
        values["productWeight"] * values["ownerLessWastage"] * values["goldRate"] / Decimal("100")
        + values["ownerLessAmountDeduction"]
    ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    hude = values["rAmount"] + values["chitAmount"] + values["digitalPayment"] + values["oldValue"]
    balance_paid = values["cashReceived"] - values["rAmount"]
    less_amount = (values["invoiceAmount"] + values["gst"]) - (hude - values["oldGoldPayment"])
    owner_less_difference = owner_less_amount - less_amount
    return hude, balance_paid, less_amount, owner_less_amount, owner_less_difference


def _gold_kpad_number_exists(cursor, kpad_no, exclude_estimate_id=None):
    if not kpad_no:
        return False

    query = """
        SELECT TOP (1) GoldEstimateID
        FROM CustomReport.dbo.GoldEstimate WITH (UPDLOCK, HOLDLOCK)
        WHERE UPPER(LTRIM(RTRIM(KPadNo))) = %s
    """
    params = [kpad_no]
    if exclude_estimate_id is not None:
        query += " AND GoldEstimateID <> %s"
        params.append(exclude_estimate_id)
    cursor.execute(query, params)
    return cursor.fetchone() is not None


def _estimate_range_sql(date_values):
    conditions, params = [], []
    from_date, from_time = date_values.get("fromDate"), date_values.get("fromTime")
    to_date, to_time = date_values.get("toDate"), date_values.get("toTime")
    if from_date and from_time:
        conditions.append("(EstimateDate > %s OR (EstimateDate = %s AND EstimateTime >= %s))")
        params.extend([from_date, from_date, from_time])
    elif from_date:
        conditions.append("EstimateDate >= %s")
        params.append(from_date)
    if to_date and to_time:
        conditions.append("(EstimateDate < %s OR (EstimateDate = %s AND EstimateTime <= %s))")
        params.extend([to_date, to_date, to_time])
    elif to_date:
        conditions.append("EstimateDate <= %s")
        params.append(to_date)
    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
    return where_clause, params


REPORTS = {
    "shared": {
        "ownerHandStockReport": shared_views.ownerHandStockReport,
        "trayPieceChainStockReport": shared_views.trayPieceChainStockReport,
        "ownerHandChainStockReport": shared_views.ownerHandChainStockReportData,
        "trayAndOwnerChainStockReport": shared_views.trayAndOwnerChainStockReport,
        "chainSizeReport": shared_views.chainSizeReport,
        "dateAndSupplierWiseChainSaleReport": shared_views.dateAndSupplierWiseChainSaleReport,
        "ornamentPurityFormReport": shared_views.ornamentPurityFormReport,
        "ornamentWastageMaster": shared_views.ornamentWastageMaster,
        "adminTimeSheetManagement": shared_views.adminTimeSheetApiAction,
    },
    "gpc": {
        "gpcEntireStockReport": gpc_views.gpcEntireStockReport,
        "gpcEntireSaleReport": gpc_views.gpcEntireSaleReport,
        "gpcChainStockReport": gpc_views.gpcChainStockReport,
        "gpcMainChainStockReport": gpc_views.gpcMainChainStockReport,
        "gpcBranchChainStockReport": gpc_views.gpcBranchChainStockReport,
        "gpcTrayChainStockReport": gpc_views.gpcTrayChainStockReport,
        "gpcProductWiseStockReport": gpc_views.gpcProductWiseStockReport,
        "gpcProSubGrsWiseStockReport": gpc_views.gpcProSubGrsWiseStockReport,
        "gpcSupProSubGrsWiseStockReport": gpc_views.gpcSupProSubGrsWiseStockReport,
        "gpcSupplierWiseSaleReport": gpc_views.gpcSupplierWiseSaleReport,
        "gpcDateAndSupplierWiseChainSaleReport": gpc_views.gpcDateAndSupplierWiseChainSaleReport,
        "ownerHandGpcEntireStockReport": gpc_views.ownerHandGpcEntireStockReport,
        "ownerHandGpcProductWiseStockReport": gpc_views.ownerHandGpcProductWiseStockReport,
        "ownerHandGpcChainStockReport": gpc_views.ownerHandGpcChainStockReport,
        "ownerHandGpcProSubGrsWiseStockReport": gpc_views.ownerHandGpcProSubGrsWiseStockReport,
        "ownerHandGpcSupProSubGrsWiseStockReport": gpc_views.ownerHandGpcSupProSubGrsWiseStockReport,
    },
    "tkg": {
        "tkgEntireStockReport": tkg_views.tkgEntireStockReport,
        "tkgEntireSaleReport": tkg_views.tkgEntireSaleReport,
        "tkgChainStockReport": tkg_views.tkgChainStockReport,
        "tkgMainChainStockReport": tkg_views.tkgMainChainStockReport,
        "tkgBranchChainStockReport": tkg_views.tkgBranchChainStockReport,
        "tkgTrayChainStockReport": tkg_views.tkgTrayChainStockReport,
        "tkgSupplierWiseSaleReport": tkg_views.tkgSupplierWiseSaleReport,
        "tkgDateAndSupplierWiseChainSaleReport": tkg_views.tkgDateAndSupplierWiseChainSaleReport,
        "tkgProductWiseStockReport": tkg_views.tkgProductWiseStockReport,
        "tkgProSubGrsWiseStockReport": tkg_views.tkgProSubGrsWiseStockReport,
        "tkgSupProSubGrsWiseStockReport": tkg_views.tkgSupProSubGrsWiseStockReport,
        "ownerHandTkgEntireStockReport": tkg_views.ownerHandTkgEntireStockReport,
        "ownerHandtkgProductWiseStockReport": tkg_views.ownerHandtkgProductWiseStockReport,
        "ownerHandTkgChainStockReport": tkg_views.ownerHandTkgChainStockReport,
        "ownerHandTkgProSubGrsWiseStockReport": tkg_views.ownerHandTkgProSubGrsWiseStockReport,
        "ownerHandTkgSupProSubGrsWiseStockReport": tkg_views.ownerHandTkgSupProSubGrsWiseStockReport,
    },
    "gsn": {
        "gsnEntireStockReport": gsn_views.gsnEntireStockReport,
        "gsnEntireSaleReport": gsn_views.gsnEntireSaleReport,
        "gsnProductWiseStockReport": gsn_views.gsnProductWiseStockReport,
        "gsnProSubGrsWiseStockReport": gsn_views.gsnProSubGrsWiseStockReport,
        "gsnSupProSubGrsWiseStockReport": gsn_views.gsnSupProSubGrsWiseStockReport,
        "gsnSupplierWiseSaleReport": gsn_views.gsnSupplierWiseSaleReport,
        "ownerHandGsnEntireStockReport": gsn_views.ownerHandGsnEntireStockReport,
        "ownerHandgsnProductWiseStockReport": gsn_views.ownerHandgsnProductWiseStockReport,
        "ownerHandGsnProSubGrsWiseStockReport": gsn_views.ownerHandGsnProSubGrsWiseStockReport,
        "ownerHandGsnSupProSubGrsWiseStockReport": gsn_views.ownerHandGsnSupProSubGrsWiseStockReport,
    },
}


class ReportAPIIndex(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        reports = [
            {
                "business": business,
                "name": report_name,
                "url": reverse("reportDataApi", kwargs={"business": business, "report_name": report_name}),
            }
            for business, business_reports in REPORTS.items()
            for report_name in business_reports
        ]
        serializer = ReportIndexSerializer({"reports": reports})
        return Response(serializer.data)


class ReportDataAPI(APIView):
    permission_classes = [AllowAny]

    def get(self, request, business, report_name):
        if business == "shared" and report_name == "ownerHandChainStockReport":
            payload = ReportPayloadSerializer({
                "report": report_name,
                "data": shared_views.get_owner_hand_chain_stock_report_data(),
            })
            return Response(payload.data)

        report_view = REPORTS.get(business, {}).get(report_name)
        if report_view is None:
            raise Http404("Report API was not found.")

        if business == "shared" and report_name in {"ornamentPurityFormReport", "ornamentWastageMaster"}:
            if not request.session.get("username"):
                return Response({"detail": "Authentication required."}, status=401)

        if report_name == "adminTimeSheetManagement" and "action" not in request.query_params:
            request._request.GET = request._request.GET.copy()
            request._request.GET["action"] = "getData"

        request._report_api_request = True
        return report_view(request)


@method_decorator(csrf_protect, name="dispatch")
class EmployeeTimeSheetAPI(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        if request.query_params.get("action") != "lastUpdate":
            return Response({"status": "invalid", "message": "Unsupported action."}, status=400)
        return shared_views.employeeTimeSheetApiAction(request)

    def post(self, request):
        serializer = EmployeeTimeSheetInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"status": "invalid", "errors": serializer.errors}, status=400)
        _copy_validated_data_to_post(request, serializer.validated_data)
        request._report_api_request = True
        return shared_views.employeeTimeSheetApiAction(request)


@method_decorator(csrf_protect, name="dispatch")
class AdminTimeSheetAPI(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        request._request.GET = request._request.GET.copy()
        request._request.GET["action"] = "getData"
        return shared_views.adminTimeSheetApiAction(request)

    def post(self, request):
        action = request.data.get("action")
        if action == "delete":
            serializer = AdminTimeSheetDeleteSerializer(data=request.data)
        elif action == "update":
            serializer = AdminTimeSheetUpdateSerializer(data=request.data)
        else:
            return Response({"status": "invalid", "message": "Unsupported action."}, status=400)
        if not serializer.is_valid():
            return Response({"status": "invalid", "errors": serializer.errors}, status=400)
        _copy_validated_data_to_post(request, serializer.validated_data, {"action": action})
        request._report_api_request = True
        return shared_views.adminTimeSheetApiAction(request)


@method_decorator(csrf_protect, name="dispatch")
class GoldEstimateAPI(APIView):
    permission_classes = [AllowAny]

    def get(self, request, estimate_id=None):
        if estimate_id is not None:
            return Response({"detail": "Method not allowed."}, status=405)
        date_filter = GoldEstimateReportFilterSerializer(data=request.query_params)
        date_filter.is_valid(raise_exception=True)
        date_values = date_filter.validated_data
        where_clause, params = _estimate_range_sql(date_values)
        cutoff_type = date_values.get("cutoffType")
        if cutoff_type:
            where_clause += " AND CutoffType = %s" if where_clause else "WHERE CutoffType = %s"
            params.append(cutoff_type)
        summary_date = date_values.get("summaryDate")
        columns = (
            "GoldEstimateID, EstimateDate, EstimateTime, KPadNo, Item, ProductWeight, CutoffType, "
            "OwnerLessWastage, OwnerLessAmountDeduction, GoldRate, OwnerLessAmount, "
            "OwnerLessDifference, InvoiceAmount, GST, "
            "RAmount, OldGoldPayment, CashReceived, DigitalPayment, ChitAmount, OldOrnament, "
            "OldKDye, OldOtherDye, OldValue, Hude, BalancePaid, LessAmount, Remarks, Reason"
        )
        rows = []
        summary_rows = []
        try:
            with connections["custom_report"].cursor() as cursor:
                if not summary_date:
                    cursor.execute(f"""
                        SELECT {columns}
                        FROM CustomReport.dbo.GoldEstimate
                        {where_clause}
                        ORDER BY EstimateDate DESC, GoldEstimateID DESC
                    """, params)
                    rows = cursor.fetchall()
                if summary_date:
                    previous_date = summary_date - timedelta(days=1)
                    cursor.execute("""
                        SELECT EstimateDate, CutoffType,
                            CAST(COALESCE(SUM(RAmount), 0) AS DECIMAL(18,2)) AS rAmount,
                            CAST(COALESCE(SUM(OldGoldPayment), 0) AS DECIMAL(18,2)) AS oldGoldPayment,
                            CAST(COALESCE(SUM(DigitalPayment), 0) AS DECIMAL(18,2)) AS digitalPayment,
                            CAST(COALESCE(SUM(ChitAmount), 0) AS DECIMAL(18,2)) AS chitAmount,
                            CAST(COALESCE(SUM(OldOrnament), 0) AS DECIMAL(18,3)) AS oldOrnament,
                            CAST(COALESCE(SUM(OldKDye), 0) AS DECIMAL(18,3)) AS oldKDye,
                            CAST(COALESCE(SUM(OldOtherDye), 0) AS DECIMAL(18,3)) AS oldOtherDye,
                            CAST(COALESCE(SUM(OldValue), 0) AS DECIMAL(18,2)) AS oldValue,
                            COUNT(*) AS billCount
                        FROM CustomReport.dbo.GoldEstimate
                        WHERE (EstimateDate = %s AND CutoffType = %s)
                           OR (EstimateDate = %s AND CutoffType = %s)
                        GROUP BY EstimateDate, CutoffType
                    """, [previous_date, "Second Cut-Off", summary_date, "First Cut-Off"])
                    summary_rows = cursor.fetchall()
        except DatabaseError:
            return Response({"detail": "Could not read CustomReport.dbo.GoldEstimate. Check the table and Django server log."}, status=503)
        keys = (
            "id", "date", "time", "kPadNo", "item", "productWeight", "cutoffType", "ownerLessWastage",
            "ownerLessAmountDeduction", "goldRate", "ownerLessAmount", "ownerLessDifference",
            "invoiceAmount", "gst", "rAmount",
            "oldGoldPayment", "cashReceived", "digitalPayment", "chitAmount", "oldOrnament",
            "oldKDye", "oldOtherDye", "oldValue", "hude", "balancePaid", "lessAmount", "remarks",
            "reason",
        )
        records = [dict(zip(keys, row)) for row in rows]
        response_data = {} if summary_date else {"results": GoldEstimateRecordSerializer(records, many=True).data}
        if summary_date:
            total_fields = (
                ("rAmount", 2), ("oldGoldPayment", 2), ("digitalPayment", 2), ("chitAmount", 2),
                ("oldOrnament", 3), ("oldKDye", 3), ("oldOtherDye", 3), ("oldValue", 2),
            )
            zero_totals = {field: f"{0:.{places}f}" for field, places in total_fields}
            totals_by_group = {}
            for summary_row in summary_rows:
                group_date, group_type, *values = summary_row
                bill_count = values.pop()
                totals_by_group[(group_date, group_type)] = {
                    "billCount": bill_count,
                    **{
                        field: format(Decimal(value or 0), f".{places}f")
                        for (field, places), value in zip(total_fields, values)
                    },
                }
            previous_group = totals_by_group.get((previous_date, "Second Cut-Off"), {})
            current_group = totals_by_group.get((summary_date, "First Cut-Off"), {})
            previous_totals = {field: previous_group.get(field, zero_totals[field]) for field, _ in total_fields}
            current_totals = {field: current_group.get(field, zero_totals[field]) for field, _ in total_fields}
            combined_totals = {
                field: format(Decimal(previous_totals[field]) + Decimal(current_totals[field]), f".{places}f")
                for field, places in total_fields
            }
            response_data["cutoffSummary"] = {
                "previousSecond": {
                    "date": previous_date.isoformat(),
                    "cutoffType": "Second Cut-Off",
                    "billCount": previous_group.get("billCount", 0),
                    "totals": previous_totals,
                },
                "currentFirst": {
                    "date": summary_date.isoformat(),
                    "cutoffType": "First Cut-Off",
                    "billCount": current_group.get("billCount", 0),
                    "totals": current_totals,
                },
                "combined": {
                    "billCount": previous_group.get("billCount", 0) + current_group.get("billCount", 0),
                    "totals": combined_totals,
                },
            }
        return Response(response_data)

    def post(self, request, estimate_id=None):
        if estimate_id is not None:
            return Response({"detail": "Method not allowed."}, status=405)
        serializer = GoldEstimateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        hude, balance_paid, less_amount, owner_less_amount, owner_less_difference = _gold_estimate_less_values(values)
        params = [
            values["date"], values["time"], hude, values["kPadNo"].strip().upper(), values["item"],
            values["cutoffType"],
            values["productWeight"], values["ownerLessWastage"],
            values["ownerLessAmountDeduction"], values["goldRate"],
            owner_less_amount, owner_less_difference,
            values["invoiceAmount"], values["gst"], values["rAmount"], values["oldGoldPayment"],
            values["cashReceived"], values["digitalPayment"], values["chitAmount"],
            values["oldOrnament"], values["oldKDye"], values["oldOtherDye"], values["oldValue"],
            values["remarks"].strip() or "No Remarks", balance_paid, less_amount,
        ]
        with transaction.atomic(using="custom_report"):
            with connections["custom_report"].cursor() as cursor:
                if _gold_kpad_number_exists(cursor, values["kPadNo"]):
                    return Response(
                        {"detail": "K Pad No. is already in use. Enter a unique value."},
                        status=409,
                    )
                cursor.execute("""
                    INSERT INTO CustomReport.dbo.GoldEstimate
                        (EstimateDate, EstimateTime, Hude, KPadNo, Item, CutoffType, ProductWeight,
                         OwnerLessWastage, OwnerLessAmountDeduction, GoldRate, OwnerLessAmount,
                         OwnerLessDifference, InvoiceAmount, GST,
                         RAmount, OldGoldPayment, CashReceived, DigitalPayment, ChitAmount,
                         OldOrnament, OldKDye, OldOtherDye, OldValue, Remarks, BalancePaid, LessAmount)
                    OUTPUT INSERTED.GoldEstimateID
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, params)
                estimate_id = cursor.fetchone()[0]
        return Response({"status": "success", "id": estimate_id, "cutoffType": values["cutoffType"]}, status=201)

    def put(self, request, estimate_id=None):
        if estimate_id is None:
            return Response({"detail": "An estimate ID is required."}, status=405)
        if estimate_id < 1:
            return Response({"detail": "A valid estimate ID is required."}, status=400)
        reason = request.data.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            return Response({"detail": "Reason is required to save this edit."}, status=400)
        if len(reason.strip()) > 500:
            return Response({"detail": "Reason must be 500 characters or fewer."}, status=400)
        serializer = GoldEstimateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        hude, balance_paid, less_amount, owner_less_amount, owner_less_difference = _gold_estimate_less_values(values)
        params = [
            values["date"], values["time"], hude, values["kPadNo"].strip().upper(), values["item"],
            values["cutoffType"],
            values["productWeight"], values["ownerLessWastage"],
            values["ownerLessAmountDeduction"], values["goldRate"],
            owner_less_amount, owner_less_difference,
            values["invoiceAmount"], values["gst"], values["rAmount"], values["oldGoldPayment"],
            values["cashReceived"], values["digitalPayment"], values["chitAmount"],
            values["oldOrnament"], values["oldKDye"], values["oldOtherDye"], values["oldValue"],
            values["remarks"].strip() or "No Remarks", balance_paid, less_amount, reason.strip(), estimate_id,
        ]
        with transaction.atomic(using="custom_report"):
            with connections["custom_report"].cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM CustomReport.dbo.GoldEstimate WHERE GoldEstimateID = %s",
                    [estimate_id],
                )
                if not cursor.fetchone():
                    return Response({"detail": "Gold estimate not found."}, status=404)
                if _gold_kpad_number_exists(cursor, values["kPadNo"], exclude_estimate_id=estimate_id):
                    return Response(
                        {"detail": "K Pad No. is already in use. Enter a unique value."},
                        status=409,
                    )
                cursor.execute("""
                    UPDATE CustomReport.dbo.GoldEstimate
                    SET EstimateDate = %s, EstimateTime = %s, Hude = %s, KPadNo = %s, Item = %s,
                        CutoffType = %s, ProductWeight = %s, OwnerLessWastage = %s,
                        OwnerLessAmountDeduction = %s, GoldRate = %s,
                        OwnerLessAmount = %s, OwnerLessDifference = %s,
                        InvoiceAmount = %s, GST = %s, RAmount = %s, OldGoldPayment = %s,
                        CashReceived = %s, DigitalPayment = %s, ChitAmount = %s, OldOrnament = %s,
                        OldKDye = %s, OldOtherDye = %s, OldValue = %s, Remarks = %s,
                        BalancePaid = %s, LessAmount = %s, Reason = %s
                    OUTPUT INSERTED.GoldEstimateID
                    WHERE GoldEstimateID = %s
                """, params)
                row = cursor.fetchone()
        if not row:
            return Response({"detail": "Gold estimate not found."}, status=404)
        return Response({
            "status": "success", "id": row[0], "cutoffType": values["cutoffType"], "reason": reason.strip(),
        })

    def delete(self, request, estimate_id=None):
        if estimate_id is None:
            return Response({"detail": "An estimate ID is required."}, status=405)
        if estimate_id < 1:
            return Response({"detail": "A valid estimate ID is required."}, status=400)
        with connections["custom_report"].cursor() as cursor:
            cursor.execute("""
                DELETE FROM CustomReport.dbo.GoldEstimate
                OUTPUT DELETED.GoldEstimateID
                WHERE GoldEstimateID = %s
            """, [estimate_id])
            row = cursor.fetchone()
        if not row:
            return Response({"detail": "Gold estimate not found."}, status=404)
        return Response({"status": "success", "id": row[0]})


class GoldEstimateKPadAvailabilityAPI(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        kpad_no = request.query_params.get("kPadNo", "").strip().upper()
        if not kpad_no:
            return Response({"available": True, "message": ""})
        if len(kpad_no) > 50:
            return Response({"detail": "K Pad No. must be 50 characters or fewer."}, status=400)

        try:
            with connections["custom_report"].cursor() as cursor:
                is_taken = _gold_kpad_number_exists(cursor, kpad_no)
        except DatabaseError:
            return Response({"detail": "Could not check K Pad No. availability."}, status=503)

        if is_taken:
            return Response({"available": False, "message": f"The K Pad No. {kpad_no} is not available."})
        return Response({"available": True, "message": f"The K Pad No. {kpad_no} is available."})


@method_decorator(csrf_protect, name="dispatch")
class NonTaggedAPI(APIView):
    permission_classes = [AllowAny]
    table_name = "CustomReport.dbo.NonTagged"
    input_fields = (
        "DelievaryDate", "DelivaryChallanNo", "Product", "SubProduct", "Pcs", "GrsWt",
        "SupplierOrAasari", "LotNo", "FromLotDate", "ToLotDate", "LotPcs", "LotWeight", "CompanyName", "Remarks",
    )
    fields = (*input_fields, "PcsDifference", "WeightDifference", "DaysDifference")

    def _require_session(self, request):
        auth = request.session.get("supplierNonTaggedAuth", {})
        if not auth.get("username"):
            return Response({"detail": "Authentication required."}, status=401)
        if auth.get("loginAdmin") != "NonTagSupplier":
            return Response({"detail": "This account is not authorized for the Supplier Wise Non-Tagged Report."}, status=403)
        return None

    @staticmethod
    def _calculated_values(values):
        # Missing weight inputs count as zero so the difference remains available.
        gross_weight = values.get("GrsWt") or Decimal("0.000")
        lot_weight = values.get("LotWeight") or Decimal("0.000")
        pcs_difference = abs((values.get("LotPcs") or 0) - (values.get("Pcs") or 0))
        weight_difference = (lot_weight - gross_weight).quantize(Decimal("0.001"))
        delivery_date = values.get("DelievaryDate")
        lot_date = values.get("FromLotDate")
        # A missing lot date is treated as the delivery date, producing zero days.
        days_difference = (lot_date - delivery_date).days if lot_date and delivery_date else 0
        return pcs_difference, weight_difference, days_difference

    def get(self, request):
        auth_error = self._require_session(request)
        if auth_error:
            return auth_error
        filters = NonTaggedReportFilterSerializer(data=request.query_params)
        if not filters.is_valid():
            return Response(filters.errors, status=400)

        conditions = []
        params = []
        filter_values = filters.validated_data
        if filter_values.get("fromDate"):
            conditions.append("DelievaryDate >= %s")
            params.append(filter_values["fromDate"])
        if filter_values.get("toDate"):
            conditions.append("DelievaryDate <= %s")
            params.append(filter_values["toDate"])
        if filter_values.get("fromLotDate"):
            conditions.append("FromLotDate >= %s")
            params.append(filter_values["fromLotDate"])
        if filter_values.get("toLotDate"):
            conditions.append("ToLotDate <= %s")
            params.append(filter_values["toLotDate"])
        if filter_values.get("companyName"):
            conditions.append("CompanyName = %s")
            params.append(filter_values["companyName"])
        for query_name, column_name in (
            ("supplier", "SupplierOrAasari"),
            ("companyName", "CompanyName"),
            ("product", "Product"),
            ("subProduct", "SubProduct"),
        ):
            value = filter_values.get(query_name)
            if value:
                conditions.append(f"{column_name} = %s")
                params.append(value)
        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        try:
            with connections["custom_report"].cursor() as cursor:
                cursor.execute(f"""
                    SELECT NonTaggedID,
                           {", ".join(self.input_fields)},
                           COALESCE(PcsDifference, ABS(COALESCE(LotPcs, 0) - COALESCE(Pcs, 0))) AS PcsDifference,
                           COALESCE(WeightDifference,
                               COALESCE(LotWeight, CONVERT(DECIMAL(18, 3), 0))
                               - COALESCE(GrsWt, CONVERT(DECIMAL(18, 3), 0))) AS WeightDifference,
                           COALESCE(DaysDifference,
                               COALESCE(DATEDIFF(DAY, DelievaryDate, FromLotDate), 0)) AS DaysDifference
                    FROM {self.table_name}
                    {where_clause}
                    ORDER BY NonTaggedID DESC
                """, params)
                rows = cursor.fetchall()
        except DatabaseError:
            return Response({"detail": "Could not read Non-Tagged records. Check the table and server log."}, status=503)
        records = [dict(zip(("NonTaggedID", *self.fields), row)) for row in rows]
        return Response({"results": NonTaggedRecordSerializer(records, many=True).data})

    def post(self, request):
        auth_error = self._require_session(request)
        if auth_error:
            return auth_error
        serializer = NonTaggedInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        pcs_difference, weight_difference, days_difference = self._calculated_values(values)
        params = [values.get(field) for field in self.input_fields] + [pcs_difference, weight_difference, days_difference]
        try:
            with transaction.atomic(using="custom_report"):
                with connections["custom_report"].cursor() as cursor:
                    cursor.execute(f"""
                        INSERT INTO {self.table_name} ({", ".join(self.fields)})
                        OUTPUT INSERTED.NonTaggedID
                        VALUES ({", ".join(["%s"] * len(self.fields))})
                    """, params)
                    record_id = cursor.fetchone()[0]
        except DatabaseError:
            return Response({"detail": "Could not save the Non-Tagged record. Check the table and server log."}, status=503)
        return Response({"status": "success", "id": record_id}, status=201)

    def put(self, request, record_id=None):
        auth_error = self._require_session(request)
        if auth_error:
            return auth_error
        if not record_id or record_id < 1:
            return Response({"detail": "A valid Non-Tagged record ID is required."}, status=400)
        serializer = NonTaggedInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        pcs_difference, weight_difference, days_difference = self._calculated_values(values)
        assignments = ", ".join(f"{field} = %s" for field in self.fields)
        params = [values.get(field) for field in self.input_fields] + [pcs_difference, weight_difference, days_difference, record_id]
        try:
            with transaction.atomic(using="custom_report"):
                with connections["custom_report"].cursor() as cursor:
                    cursor.execute(f"""
                        UPDATE {self.table_name}
                        SET {assignments}
                        OUTPUT INSERTED.NonTaggedID
                        WHERE NonTaggedID = %s
                    """, params)
                    row = cursor.fetchone()
        except DatabaseError:
            return Response({"detail": "Could not update the Non-Tagged record. Check the table and server log."}, status=503)
        if not row:
            return Response({"detail": "Non-Tagged record not found."}, status=404)
        return Response({"status": "success", "id": row[0]})

    def delete(self, request, record_id=None):
        auth_error = self._require_session(request)
        if auth_error:
            return auth_error
        if not record_id or record_id < 1:
            return Response({"detail": "A valid Non-Tagged record ID is required."}, status=400)
        try:
            with connections["custom_report"].cursor() as cursor:
                cursor.execute(f"""
                    DELETE FROM {self.table_name}
                    OUTPUT DELETED.NonTaggedID
                    WHERE NonTaggedID = %s
                """, [record_id])
                row = cursor.fetchone()
        except DatabaseError:
            return Response({"detail": "Could not delete the Non-Tagged record. Check the server log."}, status=503)
        if not row:
            return Response({"detail": "Non-Tagged record not found."}, status=404)
        return Response({"status": "success", "id": row[0]})


@method_decorator(csrf_protect, name="dispatch")
class NonTaggedConsolidatedReportAPI(APIView):
    permission_classes = [AllowAny]
    table_name = "CustomReport.dbo.NonTagged"
    minimum_weight = Decimal("0.800")
    weight_difference_expression = (
        "COALESCE(WeightDifference, "
        "COALESCE(LotWeight, CONVERT(DECIMAL(18, 3), 0)) "
        "- COALESCE(GrsWt, CONVERT(DECIMAL(18, 3), 0)))"
    )

    def get(self, request):
        auth = request.session.get("supplierNonTaggedAuth", {})
        if not auth.get("username"):
            return Response({"detail": "Authentication required."}, status=401)
        if auth.get("loginAdmin") != "NonTagSupplier":
            return Response({"detail": "This account is not authorized for the Supplier Wise Non-Tagged Report."}, status=403)

        filters = NonTaggedReportFilterSerializer(data=request.query_params)
        if not filters.is_valid():
            return Response(filters.errors, status=400)

        difference = self.weight_difference_expression
        conditions = [f"ABS({difference}) >= %s"]
        params = [self.minimum_weight]
        values = filters.validated_data
        method = request.query_params.get("method", "1")
        if method not in {"1", "2"}:
            return Response({"detail": "Method must be 1 or 2."}, status=400)
        if values.get("fromDate"):
            conditions.append("DelievaryDate >= %s")
            params.append(values["fromDate"])
        if values.get("toDate"):
            conditions.append("DelievaryDate <= %s")
            params.append(values["toDate"])
        for query_name, column_name in (
            ("supplier", "SupplierOrAasari"),
            ("companyName", "CompanyName"),
            ("product", "Product"),
            ("subProduct", "SubProduct"),
        ):
            value = values.get(query_name)
            if value:
                conditions.append(f"{column_name} = %s")
                params.append(value)
        if method == "2":
            try:
                with connections["custom_report"].cursor() as cursor:
                    cursor.execute(f"""
                        SELECT CompanyName, SupplierOrAasari, Product, SubProduct,
                               SUM(CAST(COALESCE(PcsDifference, ABS(COALESCE(LotPcs, 0) - COALESCE(Pcs, 0))) AS BIGINT)) AS Pcs,
                               SUM(ABS({difference})) AS Weight
                        FROM {self.table_name}
                        WHERE {" AND ".join(conditions)}
                        GROUP BY CompanyName, SupplierOrAasari, Product, SubProduct
                        ORDER BY CompanyName, SupplierOrAasari, Product, SubProduct
                    """, params)
                    method2_rows = cursor.fetchall()
            except DatabaseError:
                return Response({"detail": "Could not build the Method 2 consolidated report. Check the server log."}, status=503)
            return Response({"method": "2", "rows": [{
                "companyName": (company or "").strip(),
                "supplier": (supplier or "").strip(),
                "product": (product or "").strip(),
                "subProduct": (sub_product or "").strip(),
                "pcs": int(pcs or 0),
                "weight": format(pcs_weight.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP), ".3f"),
            } for company, supplier, product, sub_product, pcs, pcs_weight in method2_rows]})

        try:
            with connections["custom_report"].cursor() as cursor:
                cursor.execute(f"""
                    SELECT Product, SupplierOrAasari, SubProduct,
                           SUM(CAST(COALESCE(PcsDifference, ABS(COALESCE(LotPcs, 0) - COALESCE(Pcs, 0))) AS BIGINT)) AS NonTaggedPcs,
                           SUM(ABS({difference})) AS NonTaggedWeight
                    FROM {self.table_name}
                    WHERE {" AND ".join(conditions)}
                    GROUP BY Product, SupplierOrAasari, SubProduct
                    ORDER BY Product, SupplierOrAasari, SubProduct
                """, params)
                rows = cursor.fetchall()
        except DatabaseError:
            return Response({"detail": "Could not build the consolidated report. Check the server log."}, status=503)

        groups = {}
        grand_total = Decimal("0.000")
        grand_total_pcs = 0
        for product, supplier, sub_product, pcs, weight in rows:
            product_name = (product or "").strip() or "Unspecified Product"
            item = {
                "supplier": (supplier or "").strip(),
                "subProduct": (sub_product or "").strip(),
                "pcs": int(pcs or 0),
                "weight": weight,
            }
            group = groups.setdefault(product_name, {"product": product_name, "items": [], "totalPcs": 0, "total": Decimal("0.000")})
            group["items"].append(item)
            group["totalPcs"] += item["pcs"]
            group["total"] += weight
            grand_total_pcs += item["pcs"]
            grand_total += weight

        def format_weight(value):
            return format(value.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP), ".3f")

        response_groups = [{
            "product": group["product"],
            "items": [{**item, "weight": format_weight(item["weight"])} for item in group["items"]],
            "totalPcs": group["totalPcs"],
            "totalWeight": format_weight(group["total"]),
        } for group in groups.values()]
        return Response({
            "fromDate": values.get("fromDate"),
            "toDate": values.get("toDate"),
            "minimumWeight": format_weight(self.minimum_weight),
            "groups": response_groups,
            "grandTotalPcs": grand_total_pcs,
            "grandTotal": format_weight(grand_total),
        })


@method_decorator(csrf_protect, name="dispatch")
class NonTaggedMonthWiseReportAPI(APIView):
    permission_classes = [AllowAny]
    table_name = "CustomReport.dbo.NonTagged"

    def get(self, request):
        auth = request.session.get("supplierNonTaggedAuth", {})
        if not auth.get("username"):
            return Response({"detail": "Authentication required."}, status=401)
        if auth.get("loginAdmin") != "NonTagSupplier":
            return Response({"detail": "This account is not authorized for Supplier Non-Tagged records."}, status=403)
        filters = NonTaggedReportFilterSerializer(data=request.query_params)
        if not filters.is_valid():
            return Response(filters.errors, status=400)
        values = filters.validated_data
        pcs_difference_sql = "ABS(COALESCE(LotPcs, 0) - COALESCE(Pcs, 0))"
        weight_difference_sql = "ABS(COALESCE(LotWeight, 0) - COALESCE(GrsWt, 0))"
        month_date_sql = "COALESCE(FromLotDate, DelievaryDate)"
        conditions = [
            f"{month_date_sql} IS NOT NULL",
            f"{pcs_difference_sql} <> 0",
        ]
        params = []
        if values.get("fromDate"):
            conditions.append(f"{month_date_sql} >= %s")
            params.append(values["fromDate"])
        if values.get("toDate"):
            conditions.append(f"{month_date_sql} <= %s")
            params.append(values["toDate"])
        try:
            with connections["custom_report"].cursor() as cursor:
                cursor.execute(f"""
                    SELECT YEAR({month_date_sql}), MONTH({month_date_sql}), SupplierOrAasari, SubProduct,
                           SUM(CAST({pcs_difference_sql} AS BIGINT)),
                           SUM({weight_difference_sql})
                    FROM {self.table_name}
                    WHERE {' AND '.join(conditions)}
                    GROUP BY YEAR({month_date_sql}), MONTH({month_date_sql}), SupplierOrAasari, SubProduct
                    ORDER BY YEAR({month_date_sql}), MONTH({month_date_sql}), SupplierOrAasari, SubProduct
                """, params)
                records = cursor.fetchall()
        except DatabaseError:
            return Response({"detail": "Could not load the month-wise report. Check the server log."}, status=503)
        month_names = ("", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
        months = {}
        grand_pcs, grand_weight = 0, Decimal("0.000")
        for year, month, supplier, sub_product, pcs, weight in records:
            key = f"{year:04d}-{month:02d}"
            bucket = months.setdefault(key, {"month": f"{month_names[month]} {year}", "items": [], "totalPcs": 0, "totalWeight": Decimal("0.000")})
            pcs, weight = int(pcs or 0), Decimal(str(weight or 0))
            bucket["items"].append({"supplier": (supplier or "").strip(), "subProduct": (sub_product or "").strip(), "pcs": pcs, "weight": format(weight.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP), ".3f")})
            bucket["totalPcs"] += pcs
            bucket["totalWeight"] += weight
            grand_pcs += pcs
            grand_weight += weight
        return Response({"months": [{**bucket, "totalWeight": format(bucket["totalWeight"].quantize(Decimal("0.001"), rounding=ROUND_HALF_UP), ".3f")} for bucket in months.values()], "grandTotalPcs": grand_pcs, "grandTotalWeight": format(grand_weight.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP), ".3f")})


@method_decorator(csrf_protect, name="dispatch")
class AasariNonTaggedConsolidatedReportAPI(APIView):
    permission_classes = [AllowAny]
    minimum_supplier_weight = Decimal("0.800")

    def get(self, request):
        auth = request.session.get("aasariNonTaggedConsolidatedAuth", {})
        if not auth.get("username"):
            return Response({"detail": "Authentication required."}, status=401)
        if auth.get("loginAdmin") != "NonTagAasari":
            return Response({"detail": "This account is not authorized for the Aasari Wise Non-Tagged Consolidated Report."}, status=403)

        filters = AasariNonTaggedConsolidatedFilterSerializer(data=request.query_params)
        if not filters.is_valid():
            return Response(filters.errors, status=400)
        as_on_date = filters.validated_data["asOnDate"]
        supplier_difference = (
            "COALESCE(WeightDifference, "
            "COALESCE(LotWeight, CONVERT(DECIMAL(18, 3), 0)) "
            "- COALESCE(GrsWt, CONVERT(DECIMAL(18, 3), 0)))"
        )

        try:
            with connections["custom_report"].cursor() as cursor:
                cursor.execute(f"""
                    ;WITH SupplierTotals AS
                    (
                        SELECT Product, SubProduct,
                               SUM(CAST(COALESCE(PcsDifference, ABS(COALESCE(LotPcs, 0) - COALESCE(Pcs, 0))) AS BIGINT)) AS Pcs,
                               SUM(ABS({supplier_difference})) AS Weight
                        FROM CustomReport.dbo.NonTagged
                        WHERE FromLotDate <= %s
                          AND ABS({supplier_difference}) >= %s
                        GROUP BY Product, SubProduct
                    ),
                    AasariDifferenceTotals AS
                    (
                        SELECT Product, SubProduct,
                               ABS(SUM(CAST(COALESCE(AasariTaggingPcs, 0) AS BIGINT))
                                   - SUM(CAST(COALESCE(AasariReciptPcs, 0) AS BIGINT))) AS Pcs,
                               ABS(SUM(COALESCE(AasariTaggingWeight, 0))
                                   - SUM(COALESCE(AasariReciptWeight, 0))) AS Weight
                        FROM CustomReport.dbo.AasariWiseNonTagged
                        WHERE DelievaryDate <= %s
                        GROUP BY Product, SubProduct
                    ),
                    AasariRanked AS
                    (
                        SELECT Product, SubProduct, ClosingPcs, ClosingWeight,
                               ROW_NUMBER() OVER (
                                   PARTITION BY Product, SubProduct
                                   ORDER BY DelievaryDate DESC, AasariNonTaggedID DESC
                               ) AS RowNumber
                        FROM CustomReport.dbo.AasariWiseNonTagged
                        WHERE DelievaryDate <= %s
                    ),
                    AasariTotals AS
                    (
                        SELECT Product, SubProduct,
                               SUM(CAST(ClosingPcs AS BIGINT)) AS Pcs,
                               SUM(ClosingWeight) AS Weight
                        FROM AasariRanked
                        WHERE RowNumber = 1
                        GROUP BY Product, SubProduct
                    ),
                    CoinDollarRanked AS
                    (
                        SELECT Product, SubProduct, ClosingPcs, ClosingWeight,
                               ROW_NUMBER() OVER (
                                   PARTITION BY Product, SubProduct
                                   ORDER BY DelievaryDate DESC, CoinDollarNonTaggedID DESC
                               ) AS RowNumber
                        FROM CustomReport.dbo.CoinDollarNonTagged
                        WHERE DelievaryDate <= %s
                    ),
                    CoinDollarTotals AS
                    (
                        SELECT Product, SubProduct,
                               SUM(CAST(ClosingPcs AS BIGINT)) AS Pcs,
                               SUM(ClosingWeight) AS Weight
                        FROM CoinDollarRanked
                        WHERE RowNumber = 1
                        GROUP BY Product, SubProduct
                    )
                    SELECT N'Supplier' AS SourceName, Product, SubProduct, Pcs, Weight FROM SupplierTotals
                    UNION ALL
                    SELECT N'AasariDifference' AS SourceName, Product, SubProduct, Pcs, Weight FROM AasariDifferenceTotals
                    UNION ALL
                    SELECT N'Total' AS SourceName, Product, SubProduct, Pcs, Weight FROM AasariTotals
                    UNION ALL
                    SELECT N'Total' AS SourceName, Product, SubProduct, Pcs, Weight FROM CoinDollarTotals
                """, [as_on_date, self.minimum_supplier_weight, as_on_date, as_on_date, as_on_date])
                source_rows = cursor.fetchall()
        except DatabaseError:
            return Response({"detail": "Could not build the Aasari Wise Non-Tagged Consolidated Report. Check that the source tables exist and review the server log."}, status=503)

        grouped = {}
        for source, raw_product, raw_sub_product, pcs, weight in source_rows:
            product = (raw_product or "").strip() or "Unspecified Product"
            sub_product = (raw_sub_product or "").strip() or "Unspecified SubProduct"
            key = (product, sub_product)
            item = grouped.setdefault(key, {
                "product": product,
                "subProduct": sub_product,
                "supplierAasariPcs": 0,
                "supplierAasariWeight": Decimal("0.000"),
                "totalPcs": 0,
                "totalWeight": Decimal("0.000"),
            })
            if source == "Supplier":
                item["supplierAasariPcs"] += int(pcs or 0)
                item["supplierAasariWeight"] += Decimal(str(weight or 0))
            elif source == "AasariDifference":
                item["supplierAasariPcs"] += int(pcs or 0)
                item["supplierAasariWeight"] += Decimal(str(weight or 0))
            else:
                item["totalPcs"] += int(pcs or 0)
                item["totalWeight"] += Decimal(str(weight or 0))

        def format_weight(value):
            return format(value.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP), ".3f")

        result_rows = []
        totals = {
            "supplierAasariPcs": 0,
            "supplierAasariWeight": Decimal("0.000"),
            "oldPcs": 0,
            "oldWeight": Decimal("0.000"),
            "totalPcs": 0,
            "totalWeight": Decimal("0.000"),
        }
        for product, sub_product in sorted(grouped, key=lambda key: (key[0].casefold(), key[1].casefold())):
            item = grouped[(product, sub_product)]
            old_pcs = abs(item["totalPcs"] - item["supplierAasariPcs"])
            old_weight = abs(item["totalWeight"] - item["supplierAasariWeight"])
            result_rows.append({
                "product": product,
                "subProduct": sub_product,
                "supplierAasariPcs": item["supplierAasariPcs"],
                "supplierAasariWeight": format_weight(item["supplierAasariWeight"]),
                "oldPcs": old_pcs,
                "oldWeight": format_weight(old_weight),
                "totalPcs": item["totalPcs"],
                "totalWeight": format_weight(item["totalWeight"]),
            })
            totals["supplierAasariPcs"] += item["supplierAasariPcs"]
            totals["supplierAasariWeight"] += item["supplierAasariWeight"]
            totals["oldPcs"] += old_pcs
            totals["oldWeight"] += old_weight
            totals["totalPcs"] += item["totalPcs"]
            totals["totalWeight"] += item["totalWeight"]

        return Response({
            "asOnDate": as_on_date.isoformat(),
            "rows": result_rows,
            "totals": {
                "supplierAasariPcs": totals["supplierAasariPcs"],
                "supplierAasariWeight": format_weight(totals["supplierAasariWeight"]),
                "oldPcs": totals["oldPcs"],
                "oldWeight": format_weight(totals["oldWeight"]),
                "totalPcs": totals["totalPcs"],
                "totalWeight": format_weight(totals["totalWeight"]),
            },
        })


@method_decorator(csrf_protect, name="dispatch")
class AasariNonTaggedAPI(APIView):
    permission_classes = [AllowAny]
    table_name = "CustomReport.dbo.AasariWiseNonTagged"
    input_fields = (
        "DelievaryDate", "Product", "SubProduct", "SupplierReciptPcs",
        "SupplierReciptWeight", "AasariReciptPcs", "AasariReciptWeight", "LotDate",
        "SupplierTaggingPcs", "SupplierTaggingWeight", "AasariTaggingPcs",
        "AasariTaggingWeight", "CompanyName", "Remarks",
    )
    movement_fields = (
        "SupplierReciptPcs", "SupplierReciptWeight", "AasariReciptPcs", "AasariReciptWeight",
        "SupplierTaggingPcs", "SupplierTaggingWeight", "AasariTaggingPcs", "AasariTaggingWeight",
    )

    def _require_session(self, request):
        auth = request.session.get("aasariNonTaggedAuth", {})
        if not auth.get("username"):
            return Response({"detail": "Authentication required."}, status=401)
        if auth.get("loginAdmin") != "NonTagAasari":
            return Response({"detail": "This account is not authorized for Aasari Wise Non-Tagged records."}, status=403)
        return None

    @staticmethod
    def _acquire_balance_lock(cursor):
        cursor.execute("""
            DECLARE @LockResult int;
            EXEC @LockResult = sys.sp_getapplock
                @Resource = %s,
                @LockMode = 'Exclusive',
                @LockOwner = 'Transaction',
                @LockTimeout = 10000;
            SELECT @LockResult;
        """, ["AasariWiseNonTaggedBalance"])
        result = cursor.fetchone()[0]
        if result < 0:
            raise RuntimeError("Aasari balance update lock could not be acquired.")

    @staticmethod
    def _movement_values(values):
        normalized = {}
        for field in AasariNonTaggedAPI.movement_fields:
            value = values.get(field)
            normalized[field] = value if value is not None else (Decimal("0.000") if "Weight" in field else 0)
        return normalized

    @classmethod
    def _closing_values(cls, opening_pcs, opening_weight, movements):
        closing_pcs = opening_pcs
        closing_weight = opening_weight
        for receipt_field, tagging_field in (
            ("SupplierReciptPcs", "SupplierTaggingPcs"),
            ("AasariReciptPcs", "AasariTaggingPcs"),
        ):
            closing_pcs += movements[receipt_field] - movements[tagging_field]
        for receipt_field, tagging_field in (
            ("SupplierReciptWeight", "SupplierTaggingWeight"),
            ("AasariReciptWeight", "AasariTaggingWeight"),
        ):
            closing_weight += movements[receipt_field] - movements[tagging_field]
        return closing_pcs, closing_weight.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    @staticmethod
    def _opening_total(cursor, delivery_date, product, include_delivery_date):
        date_operator = "<=" if include_delivery_date else "<"
        cursor.execute(f"""
            SELECT
                COALESCE(SUM(COALESCE(SupplierReciptPcs, 0) + COALESCE(AasariReciptPcs, 0)
                    - COALESCE(SupplierTaggingPcs, 0) - COALESCE(AasariTaggingPcs, 0)), 0),
                COALESCE(SUM(COALESCE(SupplierReciptWeight, 0) + COALESCE(AasariReciptWeight, 0)
                    - COALESCE(SupplierTaggingWeight, 0) - COALESCE(AasariTaggingWeight, 0)), 0)
            FROM {AasariNonTaggedAPI.table_name}
            WHERE DelievaryDate {date_operator} %s
              AND (Product = %s OR (Product IS NULL AND %s IS NULL))
        """, [delivery_date, product, product])
        previous = cursor.fetchone()
        return previous if previous else (0, Decimal("0.000"))

    @staticmethod
    def _opening_before(cursor, delivery_date, product):
        return AasariNonTaggedAPI._opening_total(cursor, delivery_date, product, False)

    @staticmethod
    def _opening_for_new_entry(cursor, delivery_date, product):
        return AasariNonTaggedAPI._opening_total(cursor, delivery_date, product, True)

    @classmethod
    def _recalculate_from(cls, cursor, delivery_date):
        balances_by_product = {}
        cursor.execute(f"""
            SELECT AasariNonTaggedID, DelievaryDate, Product, {", ".join(cls.movement_fields)}
            FROM {cls.table_name}
            WHERE DelievaryDate >= %s
            ORDER BY DelievaryDate ASC, AasariNonTaggedID ASC
        """, [delivery_date])
        records = cursor.fetchall()
        for record in records:
            record_id, current_date, product, *raw_movements = record
            if product not in balances_by_product:
                balances_by_product[product] = cls._opening_before(cursor, delivery_date, product)
            opening_pcs, opening_weight = balances_by_product[product]
            movements = dict(zip(cls.movement_fields, raw_movements))
            movements = cls._movement_values(movements)
            closing_pcs, closing_weight = cls._closing_values(opening_pcs, opening_weight, movements)
            cursor.execute(f"""
                UPDATE {cls.table_name}
                SET OpeningPcs = %s, OpeningWeight = %s, ClosingPcs = %s, ClosingWeight = %s
                WHERE AasariNonTaggedID = %s
            """, [opening_pcs, opening_weight, closing_pcs, closing_weight, record_id])
            balances_by_product[product] = (closing_pcs, closing_weight)

    def get(self, request):
        auth_error = self._require_session(request)
        if auth_error:
            return auth_error
        filters = AasariNonTaggedFilterSerializer(data=request.query_params)
        if not filters.is_valid():
            return Response(filters.errors, status=400)
        try:
            with connections["custom_report"].cursor() as cursor:
                cursor.execute(f"""
                    SELECT AasariNonTaggedID, DelievaryDate, Product, SubProduct,
                           OpeningPcs, OpeningWeight,
                           SupplierReciptPcs, SupplierReciptWeight, AasariReciptPcs,
                           AasariReciptWeight, LotDate, SupplierTaggingPcs, SupplierTaggingWeight,
                           AasariTaggingPcs, AasariTaggingWeight, ClosingPcs, ClosingWeight,
                           CompanyName, Remarks
                    FROM {self.table_name}
                    ORDER BY DelievaryDate ASC, AasariNonTaggedID ASC
                """)
                rows = cursor.fetchall()
        except DatabaseError:
            return Response({"detail": "Could not read Aasari Wise Non-Tagged records. Check the table and server log."}, status=503)
        fields = (
            "AasariNonTaggedID", "DelievaryDate", "Product", "SubProduct", "OpeningPcs", "OpeningWeight",
            "SupplierReciptPcs", "SupplierReciptWeight", "AasariReciptPcs", "AasariReciptWeight", "LotDate",
            "SupplierTaggingPcs", "SupplierTaggingWeight", "AasariTaggingPcs", "AasariTaggingWeight",
            "ClosingPcs", "ClosingWeight", "CompanyName", "Remarks",
        )
        records = [dict(zip(fields, row)) for row in rows]
        records_by_date_product = {}
        products = set()
        dates = set()
        for record in records:
            product = record["Product"]
            raw_delivery_date = record["DelievaryDate"]
            delivery_date_key = (
                raw_delivery_date.isoformat()[:10]
                if callable(getattr(raw_delivery_date, "isoformat", None))
                else str(raw_delivery_date).strip()[:10]
            )
            record["_deliveryDateKey"] = delivery_date_key
            dates.add(delivery_date_key)
            products.add(product)
            records_by_date_product.setdefault((delivery_date_key, product), []).append(record)

        requested_product = filters.validated_data.get("product")
        requested_sub_product = filters.validated_data.get("subProduct")

        def matches_filter(value, requested):
            return not requested or (value or "").strip().casefold() == requested.casefold()

        balances_by_product = {}
        result_records = []
        for current_date in sorted(dates):
            for product in sorted(products, key=lambda value: (value is None, (value or "").casefold())):
                opening_pcs, opening_weight = balances_by_product.get(product, (0, Decimal("0.000")))
                day_records = records_by_date_product.get((current_date, product), [])
                if day_records:
                    for record in day_records:
                        movements = self._movement_values(record)
                        closing_pcs, closing_weight = self._closing_values(opening_pcs, opening_weight, movements)
                        calculated_record = {
                            **record,
                            "OpeningPcs": opening_pcs,
                            "OpeningWeight": opening_weight,
                            "ClosingPcs": closing_pcs,
                            "ClosingWeight": closing_weight,
                        }
                        if (
                            matches_filter(product, requested_product)
                            and matches_filter(record.get("SubProduct"), requested_sub_product)
                        ):
                            serialized = dict(AasariNonTaggedRecordSerializer(calculated_record).data)
                            serialized["isCarryForward"] = False
                            result_records.append(serialized)
                        opening_pcs, opening_weight = closing_pcs, closing_weight
                    balances_by_product[product] = (opening_pcs, opening_weight)

        result_records.sort(
            key=lambda record: (
                record.get("_deliveryDateKey")
                or (
                    record["DelievaryDate"].isoformat()[:10]
                    if callable(getattr(record["DelievaryDate"], "isoformat", None))
                    else str(record["DelievaryDate"]).strip()[:10]
                ),
                (record.get("Product") or "").casefold(),
                record.get("AasariNonTaggedID") or 0,
            ),
            reverse=True,
        )
        for record in result_records:
            record.pop("_deliveryDateKey", None)
        return Response({"results": result_records})

    def post(self, request):
        auth_error = self._require_session(request)
        if auth_error:
            return auth_error
        serializer = AasariNonTaggedInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        movements = self._movement_values(values)
        try:
            with transaction.atomic(using="custom_report"):
                with connections["custom_report"].cursor() as cursor:
                    self._acquire_balance_lock(cursor)
                    opening_pcs, opening_weight = self._opening_for_new_entry(
                        cursor, values["DelievaryDate"], values.get("Product")
                    )
                    closing_pcs, closing_weight = self._closing_values(opening_pcs, opening_weight, movements)
                    fields = (*self.input_fields, "OpeningPcs", "OpeningWeight", "ClosingPcs", "ClosingWeight")
                    params = [movements[field] if field in movements else values.get(field) for field in self.input_fields]
                    params += [opening_pcs, opening_weight, closing_pcs, closing_weight]
                    cursor.execute(f"""
                        INSERT INTO {self.table_name} ({", ".join(fields)})
                        OUTPUT INSERTED.AasariNonTaggedID
                        VALUES ({", ".join(["%s"] * len(fields))})
                    """, params)
                    record_id = cursor.fetchone()[0]
                    self._recalculate_from(cursor, values["DelievaryDate"])
        except DatabaseError:
            return Response({"detail": "Could not save the Aasari Wise Non-Tagged record. Check the table and server log."}, status=503)
        except RuntimeError:
            return Response({"detail": "The balance is being updated by another request. Try again."}, status=409)
        return Response({"status": "success", "id": record_id}, status=201)

    def put(self, request, record_id=None):
        auth_error = self._require_session(request)
        if auth_error:
            return auth_error
        if not record_id or record_id < 1:
            return Response({"detail": "A valid Aasari Non-Tagged record ID is required."}, status=400)
        serializer = AasariNonTaggedInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        movements = self._movement_values(values)
        try:
            with transaction.atomic(using="custom_report"):
                with connections["custom_report"].cursor() as cursor:
                    self._acquire_balance_lock(cursor)
                    cursor.execute(f"SELECT DelievaryDate FROM {self.table_name} WHERE AasariNonTaggedID = %s", [record_id])
                    previous = cursor.fetchone()
                    if not previous:
                        return Response({"detail": "Aasari Non-Tagged record not found."}, status=404)
                    old_date = previous[0]
                    assignments = ", ".join(f"{field} = %s" for field in self.input_fields)
                    cursor.execute(f"UPDATE {self.table_name} SET {assignments} WHERE AasariNonTaggedID = %s", [movements[field] if field in movements else values.get(field) for field in self.input_fields] + [record_id])
                    self._recalculate_from(cursor, min(old_date, values["DelievaryDate"]))
        except DatabaseError:
            return Response({"detail": "Could not update the Aasari Wise Non-Tagged record. Check the table and server log."}, status=503)
        except RuntimeError:
            return Response({"detail": "The balance is being updated by another request. Try again."}, status=409)
        return Response({"status": "success", "id": record_id})

    def delete(self, request, record_id=None):
        auth_error = self._require_session(request)
        if auth_error:
            return auth_error
        if not record_id or record_id < 1:
            return Response({"detail": "A valid Aasari Non-Tagged record ID is required."}, status=400)
        try:
            with transaction.atomic(using="custom_report"):
                with connections["custom_report"].cursor() as cursor:
                    self._acquire_balance_lock(cursor)
                    cursor.execute(f"SELECT DelievaryDate FROM {self.table_name} WHERE AasariNonTaggedID = %s", [record_id])
                    existing = cursor.fetchone()
                    if not existing:
                        return Response({"detail": "Aasari Non-Tagged record not found."}, status=404)
                    cursor.execute(f"DELETE FROM {self.table_name} WHERE AasariNonTaggedID = %s", [record_id])
                    self._recalculate_from(cursor, existing[0])
        except DatabaseError:
            return Response({"detail": "Could not delete the Aasari Wise Non-Tagged record. Check the table and server log."}, status=503)
        except RuntimeError:
            return Response({"detail": "The balance is being updated by another request. Try again."}, status=409)
        return Response({"status": "success", "id": record_id})


@method_decorator(csrf_protect, name="dispatch")
class CoinDollarNonTaggedAPI(APIView):
    permission_classes = [AllowAny]
    table_name = "CustomReport.dbo.CoinDollarNonTagged"
    input_fields = (
        "DelievaryDate", "Product", "SubProduct", "SupplierReciptPcs", "SupplierReciptWeight",
        "SaleReturnReciptPcs", "SaleReturnReciptWeight", "KVCoinReciptPcs", "KVCoinReciptWeight",
        "SupplierTaggingPcs", "SupplierTaggingWeight", "AasariTaggingPcs", "AasariTaggingWeight",
        "CompanyName", "Remarks",
    )
    movement_fields = (
        "SupplierReciptPcs", "SupplierReciptWeight", "SaleReturnReciptPcs", "SaleReturnReciptWeight",
        "KVCoinReciptPcs", "KVCoinReciptWeight", "SupplierTaggingPcs", "SupplierTaggingWeight",
        "AasariTaggingPcs", "AasariTaggingWeight",
    )

    def _require_session(self, request):
        auth = request.session.get("coinDollarNonTaggedAuth", {})
        if not auth.get("username"):
            return Response({"detail": "Authentication required."}, status=401)
        if auth.get("loginAdmin") != "NonTagAasari":
            return Response({"detail": "This account is not authorized for Coin Dollar Non-Tagged records."}, status=403)
        return None

    @staticmethod
    def _acquire_balance_lock(cursor):
        cursor.execute("""
            DECLARE @LockResult int;
            EXEC @LockResult = sys.sp_getapplock
                @Resource = %s,
                @LockMode = 'Exclusive',
                @LockOwner = 'Transaction',
                @LockTimeout = 10000;
            SELECT @LockResult;
        """, ["CoinDollarNonTaggedBalance"])
        result = cursor.fetchone()[0]
        if result < 0:
            raise RuntimeError("Coin Dollar balance update lock could not be acquired.")

    @classmethod
    def _movement_values(cls, values):
        return {
            field: values.get(field) if values.get(field) is not None
            else (Decimal("0.000") if "Weight" in field else 0)
            for field in cls.movement_fields
        }

    @classmethod
    def _closing_values(cls, opening_pcs, opening_weight, movements):
        closing_pcs = (
            opening_pcs
            + movements["SupplierReciptPcs"]
            + movements["SaleReturnReciptPcs"]
            + movements["KVCoinReciptPcs"]
            - movements["SupplierTaggingPcs"]
            - movements["AasariTaggingPcs"]
        )
        closing_weight = (
            opening_weight
            + movements["SupplierReciptWeight"]
            + movements["SaleReturnReciptWeight"]
            + movements["KVCoinReciptWeight"]
            - movements["SupplierTaggingWeight"]
            - movements["AasariTaggingWeight"]
        )
        return closing_pcs, closing_weight.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    @classmethod
    def _opening_total(cls, cursor, delivery_date, product, sub_product, include_delivery_date):
        date_operator = "<=" if include_delivery_date else "<"
        cursor.execute(f"""
            SELECT
                COALESCE(SUM(COALESCE(SupplierReciptPcs, 0) + COALESCE(SaleReturnReciptPcs, 0)
                    + COALESCE(KVCoinReciptPcs, 0) - COALESCE(SupplierTaggingPcs, 0)
                    - COALESCE(AasariTaggingPcs, 0)), 0),
                COALESCE(SUM(COALESCE(SupplierReciptWeight, 0) + COALESCE(SaleReturnReciptWeight, 0)
                    + COALESCE(KVCoinReciptWeight, 0) - COALESCE(SupplierTaggingWeight, 0)
                    - COALESCE(AasariTaggingWeight, 0)), 0)
            FROM {cls.table_name}
            WHERE DelievaryDate {date_operator} %s
              AND Product = %s
              AND (SubProduct = %s OR (SubProduct IS NULL AND %s IS NULL))
        """, [delivery_date, product, sub_product, sub_product])
        totals = cursor.fetchone()
        return totals if totals else (0, Decimal("0.000"))

    @classmethod
    def _opening_before(cls, cursor, delivery_date, product, sub_product):
        return cls._opening_total(cursor, delivery_date, product, sub_product, False)

    @classmethod
    def _opening_for_new_entry(cls, cursor, delivery_date, product, sub_product):
        return cls._opening_total(cursor, delivery_date, product, sub_product, True)

    @classmethod
    def _recalculate_from(cls, cursor, delivery_date):
        balances_by_key = {}
        cursor.execute(f"""
            SELECT CoinDollarNonTaggedID, DelievaryDate, Product, SubProduct, {", ".join(cls.movement_fields)}
            FROM {cls.table_name}
            WHERE DelievaryDate >= %s
            ORDER BY DelievaryDate ASC, CoinDollarNonTaggedID ASC
        """, [delivery_date])
        for row in cursor.fetchall():
            record_id, _current_date, product, sub_product, *raw_movements = row
            balance_key = (product, sub_product)
            if balance_key not in balances_by_key:
                balances_by_key[balance_key] = cls._opening_before(cursor, delivery_date, product, sub_product)
            opening_pcs, opening_weight = balances_by_key[balance_key]
            movements = cls._movement_values(dict(zip(cls.movement_fields, raw_movements)))
            closing_pcs, closing_weight = cls._closing_values(opening_pcs, opening_weight, movements)
            cursor.execute(f"""
                UPDATE {cls.table_name}
                SET OpeningPcs = %s, OpeningWeight = %s, ClosingPcs = %s, ClosingWeight = %s
                WHERE CoinDollarNonTaggedID = %s
            """, [opening_pcs, opening_weight, closing_pcs, closing_weight, record_id])
            balances_by_key[balance_key] = (closing_pcs, closing_weight)

    @staticmethod
    def _date_key(value):
        if callable(getattr(value, "isoformat", None)):
            return value.isoformat()[:10]
        return str(value).strip()[:10]

    @staticmethod
    def _matches_filter(value, requested):
        return not requested or (value or "").strip().casefold() == requested.casefold()

    def get(self, request):
        auth_error = self._require_session(request)
        if auth_error:
            return auth_error
        filters = CoinDollarNonTaggedFilterSerializer(data=request.query_params)
        if not filters.is_valid():
            return Response(filters.errors, status=400)
        try:
            with connections["custom_report"].cursor() as cursor:
                cursor.execute(f"""
                    SELECT CoinDollarNonTaggedID, DelievaryDate, Product, SubProduct,
                           OpeningPcs, OpeningWeight,
                           SupplierReciptPcs, SupplierReciptWeight,
                           SaleReturnReciptPcs, SaleReturnReciptWeight,
                           KVCoinReciptPcs, KVCoinReciptWeight,
                           SupplierTaggingPcs, SupplierTaggingWeight,
                           AasariTaggingPcs, AasariTaggingWeight,
                           ClosingPcs, ClosingWeight, CompanyName, Remarks
                    FROM {self.table_name}
                    ORDER BY DelievaryDate ASC, CoinDollarNonTaggedID ASC
                """)
                rows = cursor.fetchall()
        except DatabaseError:
            return Response({"detail": "Could not read Coin Dollar Non-Tagged records. Check the table and server log."}, status=503)

        fields = (
            "CoinDollarNonTaggedID", "DelievaryDate", "Product", "SubProduct", "OpeningPcs", "OpeningWeight",
            "SupplierReciptPcs", "SupplierReciptWeight", "SaleReturnReciptPcs", "SaleReturnReciptWeight",
            "KVCoinReciptPcs", "KVCoinReciptWeight", "SupplierTaggingPcs", "SupplierTaggingWeight",
            "AasariTaggingPcs", "AasariTaggingWeight", "ClosingPcs", "ClosingWeight", "CompanyName", "Remarks",
        )
        records = [dict(zip(fields, row)) for row in rows]
        records_by_date_key = {}
        for record in records:
            key = (record["Product"], record["SubProduct"])
            date_key = self._date_key(record["DelievaryDate"])
            record["_deliveryDateKey"] = date_key
            records_by_date_key.setdefault((date_key, key), []).append(record)

        requested_product = filters.validated_data.get("product")
        requested_sub_product = filters.validated_data.get("subProduct")
        balances_by_key = {}
        result_records = []
        for date_key, balance_key in sorted(
            records_by_date_key,
            key=lambda item: (
                item[0],
                item[1][0] is None,
                (item[1][0] or "").casefold(),
                item[1][1] is None,
                (item[1][1] or "").casefold(),
            ),
        ):
            day_records = records_by_date_key[(date_key, balance_key)]
            opening_pcs, opening_weight = balances_by_key.get(balance_key, (0, Decimal("0.000")))
            for record in day_records:
                movements = self._movement_values(record)
                closing_pcs, closing_weight = self._closing_values(opening_pcs, opening_weight, movements)
                calculated_record = {
                    **record,
                    "OpeningPcs": opening_pcs,
                    "OpeningWeight": opening_weight,
                    "ClosingPcs": closing_pcs,
                    "ClosingWeight": closing_weight,
                }
                if (
                    self._matches_filter(balance_key[0], requested_product)
                    and self._matches_filter(balance_key[1], requested_sub_product)
                ):
                    serialized = dict(CoinDollarNonTaggedRecordSerializer(calculated_record).data)
                    serialized["isCarryForward"] = False
                    result_records.append(serialized)
                opening_pcs, opening_weight = closing_pcs, closing_weight
            balances_by_key[balance_key] = (opening_pcs, opening_weight)

        result_records.sort(
            key=lambda record: (
                self._date_key(record["DelievaryDate"]),
                (record.get("Product") or "").casefold(),
                (record.get("SubProduct") or "").casefold(),
                record.get("CoinDollarNonTaggedID") or 0,
            ),
            reverse=True,
        )
        return Response({"results": result_records})

    def post(self, request):
        auth_error = self._require_session(request)
        if auth_error:
            return auth_error
        serializer = CoinDollarNonTaggedInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        movements = self._movement_values(values)
        product, sub_product = values["Product"], values.get("SubProduct")
        try:
            with transaction.atomic(using="custom_report"):
                with connections["custom_report"].cursor() as cursor:
                    self._acquire_balance_lock(cursor)
                    opening_pcs, opening_weight = self._opening_for_new_entry(
                        cursor, values["DelievaryDate"], product, sub_product
                    )
                    closing_pcs, closing_weight = self._closing_values(opening_pcs, opening_weight, movements)
                    fields = (*self.input_fields, "OpeningPcs", "OpeningWeight", "ClosingPcs", "ClosingWeight")
                    params = [movements[field] if field in movements else values.get(field) for field in self.input_fields]
                    params += [opening_pcs, opening_weight, closing_pcs, closing_weight]
                    cursor.execute(f"""
                        INSERT INTO {self.table_name} ({", ".join(fields)})
                        OUTPUT INSERTED.CoinDollarNonTaggedID
                        VALUES ({", ".join(["%s"] * len(fields))})
                    """, params)
                    record_id = cursor.fetchone()[0]
                    self._recalculate_from(cursor, values["DelievaryDate"])
        except DatabaseError:
            return Response({"detail": "Could not save the Coin Dollar Non-Tagged record. Check the table and server log."}, status=503)
        except RuntimeError:
            return Response({"detail": "The balance is being updated by another request. Try again."}, status=409)
        return Response({"status": "success", "id": record_id}, status=201)

    def put(self, request, record_id=None):
        auth_error = self._require_session(request)
        if auth_error:
            return auth_error
        if not record_id or record_id < 1:
            return Response({"detail": "A valid Coin Dollar Non-Tagged record ID is required."}, status=400)
        serializer = CoinDollarNonTaggedInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        movements = self._movement_values(values)
        try:
            with transaction.atomic(using="custom_report"):
                with connections["custom_report"].cursor() as cursor:
                    self._acquire_balance_lock(cursor)
                    cursor.execute(f"SELECT DelievaryDate FROM {self.table_name} WHERE CoinDollarNonTaggedID = %s", [record_id])
                    existing = cursor.fetchone()
                    if not existing:
                        return Response({"detail": "Coin Dollar Non-Tagged record not found."}, status=404)
                    old_date = existing[0]
                    assignments = ", ".join(f"{field} = %s" for field in self.input_fields)
                    params = [movements[field] if field in movements else values.get(field) for field in self.input_fields]
                    cursor.execute(
                        f"UPDATE {self.table_name} SET {assignments} WHERE CoinDollarNonTaggedID = %s",
                        [*params, record_id],
                    )
                    self._recalculate_from(cursor, min(old_date, values["DelievaryDate"]))
        except DatabaseError:
            return Response({"detail": "Could not update the Coin Dollar Non-Tagged record. Check the table and server log."}, status=503)
        except RuntimeError:
            return Response({"detail": "The balance is being updated by another request. Try again."}, status=409)
        return Response({"status": "success", "id": record_id})

    def delete(self, request, record_id=None):
        auth_error = self._require_session(request)
        if auth_error:
            return auth_error
        if not record_id or record_id < 1:
            return Response({"detail": "A valid Coin Dollar Non-Tagged record ID is required."}, status=400)
        try:
            with transaction.atomic(using="custom_report"):
                with connections["custom_report"].cursor() as cursor:
                    self._acquire_balance_lock(cursor)
                    cursor.execute(f"SELECT DelievaryDate FROM {self.table_name} WHERE CoinDollarNonTaggedID = %s", [record_id])
                    existing = cursor.fetchone()
                    if not existing:
                        return Response({"detail": "Coin Dollar Non-Tagged record not found."}, status=404)
                    cursor.execute(f"DELETE FROM {self.table_name} WHERE CoinDollarNonTaggedID = %s", [record_id])
                    self._recalculate_from(cursor, existing[0])
        except DatabaseError:
            return Response({"detail": "Could not delete the Coin Dollar Non-Tagged record. Check the table and server log."}, status=503)
        except RuntimeError:
            return Response({"detail": "The balance is being updated by another request. Try again."}, status=409)
        return Response({"status": "success", "id": record_id})

@method_decorator(csrf_protect, name="dispatch")
class GoldEstimateMultipleAPI(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = GoldEstimateMultipleInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        item = ", ".join(values["products"])
        hude = values["rAmount"] + values["chitAmount"] + values["digitalPayment"] + values["oldValue"]
        balance_paid = values["cashReceived"] - values["rAmount"]
        less_amount = (values["invoiceAmount"] + values["gst"]) - (hude - values["oldGoldPayment"])
        params = [
            values["date"], values["time"], hude, values["kPadNo"].strip().upper(), item,
            values["cutoffType"],
            None, None, None, None, None, None,
            values["invoiceAmount"], values["gst"], values["rAmount"],
            values["oldGoldPayment"], values["cashReceived"], values["digitalPayment"],
            values["chitAmount"], values["oldOrnament"], values["oldKDye"],
            values["oldOtherDye"], values["oldValue"], values["remarks"].strip() or "No Remarks",
            balance_paid, less_amount,
        ]

        with transaction.atomic(using="custom_report"):
            with connections["custom_report"].cursor() as cursor:
                if _gold_kpad_number_exists(cursor, values["kPadNo"]):
                    return Response(
                        {"detail": "K Pad No. is already in use. Enter a unique value."},
                        status=409,
                    )
                cursor.execute("""
                    INSERT INTO CustomReport.dbo.GoldEstimate
                        (EstimateDate, EstimateTime, Hude, KPadNo, Item, CutoffType, ProductWeight,
                         OwnerLessWastage, OwnerLessAmountDeduction, GoldRate, OwnerLessAmount,
                         OwnerLessDifference, InvoiceAmount, GST, RAmount, OldGoldPayment,
                         CashReceived, DigitalPayment, ChitAmount, OldOrnament, OldKDye,
                         OldOtherDye, OldValue, Remarks, BalancePaid, LessAmount)
                    OUTPUT INSERTED.GoldEstimateID
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, params)
                estimate_id = cursor.fetchone()[0]

        return Response({"status": "success", "id": estimate_id, "ids": [estimate_id], "item": item,
                         "cutoffType": values["cutoffType"]}, status=201)


@method_decorator(csrf_protect, name="dispatch")
class SilverEstimateAPI(APIView):
    permission_classes = [AllowAny]

    def get(self, request, estimate_id=None):
        if estimate_id is not None:
            return Response({"detail": "Method not allowed."}, status=405)
        date_filter = EstimateDateRangeSerializer(data=request.query_params)
        date_filter.is_valid(raise_exception=True)
        date_values = date_filter.validated_data
        where_clause, params = _estimate_range_sql(date_values)
        columns = (
            "SilverEstimateID, EstimateDate, EstimateTime, KPadNo, NetValue, CashReceived, "
            "OldSilverPayment, DigitalPayment, ChitAmount, KSheetWeight, PhysicalWeight, "
            "OldGoldValue, BalancePaid, Remarks"
        )
        try:
            with connections["custom_report"].cursor() as cursor:
                cursor.execute(f"""
                    SELECT {columns}
                    FROM CustomReport.dbo.SilverEstimate
                    {where_clause}
                    ORDER BY EstimateDate DESC, SilverEstimateID DESC
                """, params)
                rows = cursor.fetchall()
        except DatabaseError:
            return Response({"detail": "Could not read CustomReport.dbo.SilverEstimate. Check the table and Django server log."}, status=503)
        keys = (
            "id", "date", "time", "kPadNo", "netValue", "cashReceived", "oldSilverPayment",
            "digitalPayment", "chitAmount", "kSheetWeight", "physicalWeight", "oldGoldValue",
            "balancePaid", "remarks",
        )
        records = [dict(zip(keys, row)) for row in rows]
        return Response({"results": SilverEstimateRecordSerializer(records, many=True).data})

    def post(self, request, estimate_id=None):
        if estimate_id is not None:
            return Response({"detail": "Method not allowed."}, status=405)
        serializer = SilverEstimateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        balance_paid = values["cashReceived"] - values["netValue"]
        params = [
            values["date"], values["time"], values["kPadNo"].strip().upper(), values["netValue"],
            values["cashReceived"], values["oldSilverPayment"], values["digitalPayment"],
            values["chitAmount"], values["kSheetWeight"], values["physicalWeight"],
            values["oldGoldValue"], values["remarks"].strip() or "No Remarks", balance_paid,
        ]
        with connections["custom_report"].cursor() as cursor:
            cursor.execute("""
                INSERT INTO CustomReport.dbo.SilverEstimate
                    (EstimateDate, EstimateTime, KPadNo, NetValue, CashReceived, OldSilverPayment,
                     DigitalPayment, ChitAmount, KSheetWeight, PhysicalWeight, OldGoldValue,
                     Remarks, BalancePaid)
                OUTPUT INSERTED.SilverEstimateID
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, params)
            estimate_id = cursor.fetchone()[0]
        return Response({"status": "success", "id": estimate_id}, status=201)

    def put(self, request, estimate_id=None):
        if estimate_id is None:
            return Response({"detail": "An estimate ID is required."}, status=405)
        if estimate_id < 1:
            return Response({"detail": "A valid estimate ID is required."}, status=400)
        serializer = SilverEstimateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        balance_paid = values["cashReceived"] - values["netValue"]
        params = [
            values["date"], values["time"], values["kPadNo"].strip().upper(), values["netValue"],
            values["cashReceived"], values["oldSilverPayment"], values["digitalPayment"],
            values["chitAmount"], values["kSheetWeight"], values["physicalWeight"],
            values["oldGoldValue"], values["remarks"].strip() or "No Remarks", balance_paid, estimate_id,
        ]
        with connections["custom_report"].cursor() as cursor:
            cursor.execute("""
                UPDATE CustomReport.dbo.SilverEstimate
                SET EstimateDate = %s, EstimateTime = %s, KPadNo = %s, NetValue = %s,
                    CashReceived = %s, OldSilverPayment = %s, DigitalPayment = %s, ChitAmount = %s,
                    KSheetWeight = %s, PhysicalWeight = %s, OldGoldValue = %s, Remarks = %s,
                    BalancePaid = %s
                OUTPUT INSERTED.SilverEstimateID
                WHERE SilverEstimateID = %s
            """, params)
            row = cursor.fetchone()
        if not row:
            return Response({"detail": "Silver estimate not found."}, status=404)
        return Response({"status": "success", "id": row[0]})

    def delete(self, request, estimate_id=None):
        if estimate_id is None:
            return Response({"detail": "An estimate ID is required."}, status=405)
        if estimate_id < 1:
            return Response({"detail": "A valid estimate ID is required."}, status=400)
        with connections["custom_report"].cursor() as cursor:
            cursor.execute("""
                DELETE FROM CustomReport.dbo.SilverEstimate
                OUTPUT DELETED.SilverEstimateID
                WHERE SilverEstimateID = %s
            """, [estimate_id])
            row = cursor.fetchone()
        if not row:
            return Response({"detail": "Silver estimate not found."}, status=404)
        return Response({"status": "success", "id": row[0]})
