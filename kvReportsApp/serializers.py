import json
from datetime import datetime, time

from django.core.serializers.json import DjangoJSONEncoder
from rest_framework import serializers

GOLD_PRODUCT_CHOICES = (
    "Bangle", "Bracelet", "Chain", "Coin", "Dollar", "Ring", "Thalimani",
    "Neclace", "Nanal", "Haram", "Stud", "Pesary", "Extra", "Others",
)

GOLD_CUTOFF_CHOICES = ("First Cut-Off", "Second Cut-Off")


class ReportDataField(serializers.Field):
    """Convert report context values (dates, decimals, defaultdicts) to JSON primitives."""

    def to_representation(self, value):
        return json.loads(json.dumps(value, cls=DjangoJSONEncoder))


class ReportPayloadSerializer(serializers.Serializer):
    report = serializers.CharField(required=False)
    data = ReportDataField()


class ReportIndexItemSerializer(serializers.Serializer):
    business = serializers.CharField()
    name = serializers.CharField()
    url = serializers.CharField()


class ReportIndexSerializer(serializers.Serializer):
    reports = ReportIndexItemSerializer(many=True)


class EmployeeTimeSheetInputSerializer(serializers.Serializer):
    date = serializers.DateField(input_formats=["%Y-%m-%d"])
    employee = serializers.CharField(max_length=100)
    leaveType = serializers.ChoiceField(choices=["None", "Half Day", "Full Day"])
    work = serializers.CharField(required=False, allow_blank=True)
    fromTime = serializers.RegexField(r"^$|^\d{2}:\d{2}$", required=False, allow_blank=True)
    toTime = serializers.RegexField(r"^$|^\d{2}:\d{2}$", required=False, allow_blank=True)
    totalHours = serializers.RegexField(r"^\d{2}:\d{2}$")


class AdminTimeSheetUpdateSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    date = serializers.DateField(input_formats=["%Y-%m-%d"])
    employee = serializers.CharField(max_length=100)
    leaveType = serializers.ChoiceField(choices=["None", "Half Day", "Full Day"])
    work = serializers.CharField(required=False, allow_blank=True)
    fromTime = serializers.RegexField(r"^$|^\d{2}:\d{2}$", required=False, allow_blank=True)
    toTime = serializers.RegexField(r"^$|^\d{2}:\d{2}$", required=False, allow_blank=True)


class AdminTimeSheetDeleteSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)


class GoldEstimateInputSerializer(serializers.Serializer):
    date = serializers.DateField(input_formats=["%Y-%m-%d"])
    time = serializers.TimeField(input_formats=["%H:%M:%S", "%H:%M"])
    kPadNo = serializers.CharField(max_length=50, allow_blank=True, required=False, default="")
    item = serializers.CharField(max_length=200)
    cutoffType = serializers.ChoiceField(choices=GOLD_CUTOFF_CHOICES, required=False, default="First Cut-Off")

    def validate_kPadNo(self, value):
        return value.strip().upper()

    def validate_item(self, value):
        items = [item.strip() for item in value.split(",")]
        if not items or any(item not in GOLD_PRODUCT_CHOICES for item in items):
            raise serializers.ValidationError("Choose a valid gold product or product combination.")
        if len(items) != len(set(items)):
            raise serializers.ValidationError("A product can only appear once in the estimate.")
        return ", ".join(items)
    productWeight = serializers.DecimalField(max_digits=10, decimal_places=3, min_value=0, required=False, default=0)
    ownerLessWastage = serializers.DecimalField(max_digits=7, decimal_places=4, min_value=0, required=False, default=0)
    ownerLessAmountDeduction = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0, required=False, default=0)
    goldRate = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0, required=False, default=0)
    invoiceAmount = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    gst = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    rAmount = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    oldGoldPayment = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    cashReceived = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    digitalPayment = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    chitAmount = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    oldOrnament = serializers.DecimalField(max_digits=18, decimal_places=3, required=False, default=0)
    oldKDye = serializers.DecimalField(max_digits=18, decimal_places=3, required=False, default=0)
    oldOtherDye = serializers.DecimalField(max_digits=18, decimal_places=3, required=False, default=0)
    oldValue = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    remarks = serializers.CharField(max_length=500, allow_blank=True, required=False, default="No Remarks")


class GoldEstimateMultipleInputSerializer(serializers.Serializer):
    date = serializers.DateField(input_formats=["%Y-%m-%d"])
    time = serializers.TimeField(input_formats=["%H:%M:%S", "%H:%M"])
    kPadNo = serializers.CharField(max_length=50, allow_blank=True, required=False, default="")
    products = serializers.ListField(
        child=serializers.ChoiceField(choices=GOLD_PRODUCT_CHOICES),
        min_length=1,
        max_length=50,
    )
    cutoffType = serializers.ChoiceField(choices=GOLD_CUTOFF_CHOICES, required=False, default="First Cut-Off")

    def validate_kPadNo(self, value):
        return value.strip().upper()
    invoiceAmount = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    gst = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    rAmount = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    oldGoldPayment = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    cashReceived = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    digitalPayment = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    chitAmount = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    oldOrnament = serializers.DecimalField(max_digits=18, decimal_places=3, required=False, default=0)
    oldKDye = serializers.DecimalField(max_digits=18, decimal_places=3, required=False, default=0)
    oldOtherDye = serializers.DecimalField(max_digits=18, decimal_places=3, required=False, default=0)
    oldValue = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    remarks = serializers.CharField(max_length=500, allow_blank=True, required=False, default="No Remarks")


class SilverEstimateInputSerializer(serializers.Serializer):
    date = serializers.DateField(input_formats=["%Y-%m-%d"])
    time = serializers.TimeField(input_formats=["%H:%M:%S", "%H:%M"])
    kPadNo = serializers.CharField(max_length=50, allow_blank=True, required=False, default="")
    netValue = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    cashReceived = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    oldSilverPayment = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    digitalPayment = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    chitAmount = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    kSheetWeight = serializers.DecimalField(max_digits=18, decimal_places=3, required=False, default=0)
    physicalWeight = serializers.DecimalField(max_digits=18, decimal_places=3, required=False, default=0)
    oldGoldValue = serializers.DecimalField(max_digits=18, decimal_places=2, required=False, default=0)
    remarks = serializers.CharField(max_length=500, allow_blank=True, required=False, default="No Remarks")


class EstimateDateRangeSerializer(serializers.Serializer):
    fromDate = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])
    fromTime = serializers.TimeField(required=False, input_formats=["%H:%M:%S", "%H:%M"])
    toDate = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])
    toTime = serializers.TimeField(required=False, input_formats=["%H:%M:%S", "%H:%M"])

    def validate(self, attrs):
        if attrs.get("fromTime") and not attrs.get("fromDate"):
            raise serializers.ValidationError({"fromDate": "From Date is required when From Time is set."})
        if attrs.get("toTime") and not attrs.get("toDate"):
            raise serializers.ValidationError({"toDate": "To Date is required when To Time is set."})
        if attrs.get("fromDate") and attrs.get("toDate"):
            from_datetime = datetime.combine(attrs["fromDate"], attrs.get("fromTime") or time.min)
            to_datetime = datetime.combine(attrs["toDate"], attrs.get("toTime") or time.max)
            if from_datetime > to_datetime:
                raise serializers.ValidationError("From Date/Time must be on or before To Date/Time.")
        return attrs


class GoldEstimateReportFilterSerializer(EstimateDateRangeSerializer):
    cutoffType = serializers.ChoiceField(choices=GOLD_CUTOFF_CHOICES, required=False)
    summaryDate = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])


class GoldEstimateRecordSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    date = serializers.DateField()
    time = serializers.TimeField()
    kPadNo = serializers.CharField()
    item = serializers.CharField()
    cutoffType = serializers.ChoiceField(choices=GOLD_CUTOFF_CHOICES)
    productWeight = serializers.DecimalField(max_digits=10, decimal_places=3, allow_null=True)
    ownerLessWastage = serializers.DecimalField(max_digits=7, decimal_places=4, allow_null=True)
    ownerLessAmountDeduction = serializers.DecimalField(max_digits=18, decimal_places=2, allow_null=True)
    goldRate = serializers.DecimalField(max_digits=18, decimal_places=2, allow_null=True)
    ownerLessAmount = serializers.DecimalField(max_digits=18, decimal_places=2, allow_null=True)
    ownerLessDifference = serializers.DecimalField(max_digits=18, decimal_places=2, allow_null=True)
    invoiceAmount = serializers.DecimalField(max_digits=18, decimal_places=2)
    gst = serializers.DecimalField(max_digits=18, decimal_places=2)
    rAmount = serializers.DecimalField(max_digits=18, decimal_places=2)
    oldGoldPayment = serializers.DecimalField(max_digits=18, decimal_places=2)
    cashReceived = serializers.DecimalField(max_digits=18, decimal_places=2)
    digitalPayment = serializers.DecimalField(max_digits=18, decimal_places=2)
    chitAmount = serializers.DecimalField(max_digits=18, decimal_places=2)
    oldOrnament = serializers.DecimalField(max_digits=18, decimal_places=3)
    oldKDye = serializers.DecimalField(max_digits=18, decimal_places=3)
    oldOtherDye = serializers.DecimalField(max_digits=18, decimal_places=3)
    oldValue = serializers.DecimalField(max_digits=18, decimal_places=2)
    hude = serializers.DecimalField(max_digits=18, decimal_places=2)
    balancePaid = serializers.DecimalField(max_digits=18, decimal_places=2)
    lessAmount = serializers.DecimalField(max_digits=18, decimal_places=2)
    remarks = serializers.CharField(allow_blank=True)
    reason = serializers.CharField(allow_null=True, allow_blank=True, required=False)


class SilverEstimateRecordSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    date = serializers.DateField()
    time = serializers.TimeField()
    kPadNo = serializers.CharField()
    netValue = serializers.DecimalField(max_digits=18, decimal_places=2)
    cashReceived = serializers.DecimalField(max_digits=18, decimal_places=2)
    oldSilverPayment = serializers.DecimalField(max_digits=18, decimal_places=2)
    digitalPayment = serializers.DecimalField(max_digits=18, decimal_places=2)
    chitAmount = serializers.DecimalField(max_digits=18, decimal_places=2)
    kSheetWeight = serializers.DecimalField(max_digits=18, decimal_places=3)
    physicalWeight = serializers.DecimalField(max_digits=18, decimal_places=3)
    oldGoldValue = serializers.DecimalField(max_digits=18, decimal_places=2)
    balancePaid = serializers.DecimalField(max_digits=18, decimal_places=2)
    remarks = serializers.CharField(allow_blank=True)


class NonTaggedInputSerializer(serializers.Serializer):
    DelievaryDate = serializers.DateField(required=False, allow_null=True, input_formats=["%Y-%m-%d"])
    DelivaryChallanNo = serializers.CharField(max_length=50, required=False, allow_null=True, allow_blank=True)
    Product = serializers.CharField(max_length=100, required=False, allow_null=True, allow_blank=True)
    SubProduct = serializers.CharField(max_length=150, required=False, allow_null=True, allow_blank=True)
    Pcs = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    LotPcs = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    GrsWt = serializers.DecimalField(max_digits=18, decimal_places=3, required=False, allow_null=True)
    SupplierOrAasari = serializers.CharField(max_length=150, required=False, allow_null=True, allow_blank=True)
    LotNo = serializers.CharField(max_length=50, required=False, allow_null=True, allow_blank=True)
    FromLotDate = serializers.DateField(required=False, allow_null=True, input_formats=["%Y-%m-%d"])
    ToLotDate = serializers.DateField(required=False, allow_null=True, input_formats=["%Y-%m-%d"])
    LotWeight = serializers.DecimalField(max_digits=18, decimal_places=3, required=False, allow_null=True)
    CompanyName = serializers.CharField(max_length=100, required=False, allow_null=True, allow_blank=True)
    Remarks = serializers.CharField(max_length=500, required=False, allow_null=True, allow_blank=True)

    def validate(self, attrs):
        for field_name, value in tuple(attrs.items()):
            if isinstance(value, str):
                attrs[field_name] = value.strip() or None
        return attrs


class NonTaggedRecordSerializer(NonTaggedInputSerializer):
    NonTaggedID = serializers.IntegerField(min_value=1)
    PcsDifference = serializers.IntegerField(required=False, allow_null=True)
    WeightDifference = serializers.DecimalField(max_digits=18, decimal_places=3, required=False, allow_null=True)
    DaysDifference = serializers.IntegerField(required=False, allow_null=True)


class NonTaggedReportFilterSerializer(serializers.Serializer):
    fromDate = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])
    toDate = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])
    fromLotDate = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])
    toLotDate = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])
    supplier = serializers.CharField(required=False, allow_blank=True, max_length=150)
    companyName = serializers.CharField(required=False, allow_blank=True, max_length=100)
    product = serializers.CharField(required=False, allow_blank=True, max_length=100)
    subProduct = serializers.CharField(required=False, allow_blank=True, max_length=150)

    def validate(self, attrs):
        from_date = attrs.get("fromDate")
        to_date = attrs.get("toDate")
        from_lot_date = attrs.get("fromLotDate")
        to_lot_date = attrs.get("toLotDate")
        if from_date and to_date and from_date > to_date:
            raise serializers.ValidationError({"toDate": "To Date must be on or after From Date."})
        if from_lot_date and to_lot_date and from_lot_date > to_lot_date:
            raise serializers.ValidationError({"toLotDate": "To Lot Date must be on or after From Lot Date."})
        for field_name in ("supplier", "companyName", "product", "subProduct"):
            if field_name in attrs:
                attrs[field_name] = attrs[field_name].strip()
        return attrs


class AasariNonTaggedInputSerializer(serializers.Serializer):
    DelievaryDate = serializers.DateField(input_formats=["%Y-%m-%d"])
    Product = serializers.CharField(max_length=100, required=False, allow_null=True, allow_blank=True)
    SubProduct = serializers.CharField(max_length=150, required=False, allow_null=True, allow_blank=True)
    SupplierReciptPcs = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    SupplierReciptWeight = serializers.DecimalField(max_digits=18, decimal_places=3, min_value=0, required=False, allow_null=True)
    AasariReciptPcs = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    AasariReciptWeight = serializers.DecimalField(max_digits=18, decimal_places=3, min_value=0, required=False, allow_null=True)
    LotDate = serializers.DateField(required=False, allow_null=True, input_formats=["%Y-%m-%d"])
    SupplierTaggingPcs = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    SupplierTaggingWeight = serializers.DecimalField(max_digits=18, decimal_places=3, min_value=0, required=False, allow_null=True)
    AasariTaggingPcs = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    AasariTaggingWeight = serializers.DecimalField(max_digits=18, decimal_places=3, min_value=0, required=False, allow_null=True)
    CompanyName = serializers.CharField(max_length=100, required=False, allow_null=True, allow_blank=True)
    Remarks = serializers.CharField(max_length=500, required=False, allow_null=True, allow_blank=True)


class AasariNonTaggedFilterSerializer(serializers.Serializer):
    product = serializers.CharField(required=False, allow_blank=True, max_length=100)
    subProduct = serializers.CharField(required=False, allow_blank=True, max_length=150)

    def validate(self, attrs):
        for field_name in ("product", "subProduct"):
            if field_name in attrs:
                attrs[field_name] = attrs[field_name].strip()
        return attrs


class AasariNonTaggedRecordSerializer(AasariNonTaggedInputSerializer):
    AasariNonTaggedID = serializers.IntegerField(min_value=1)
    OpeningPcs = serializers.IntegerField()
    OpeningWeight = serializers.DecimalField(max_digits=18, decimal_places=3)
    ClosingPcs = serializers.IntegerField()
    ClosingWeight = serializers.DecimalField(max_digits=18, decimal_places=3)


class CoinDollarNonTaggedInputSerializer(serializers.Serializer):
    DelievaryDate = serializers.DateField(input_formats=["%Y-%m-%d"])
    Product = serializers.CharField(max_length=100, default="Coin Dollar")
    SubProduct = serializers.CharField(max_length=150, required=False, allow_null=True, allow_blank=True)
    SupplierReciptPcs = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    SupplierReciptWeight = serializers.DecimalField(max_digits=18, decimal_places=3, min_value=0, required=False, allow_null=True)
    SaleReturnReciptPcs = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    SaleReturnReciptWeight = serializers.DecimalField(max_digits=18, decimal_places=3, min_value=0, required=False, allow_null=True)
    KVCoinReciptPcs = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    KVCoinReciptWeight = serializers.DecimalField(max_digits=18, decimal_places=3, min_value=0, required=False, allow_null=True)
    SupplierTaggingPcs = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    SupplierTaggingWeight = serializers.DecimalField(max_digits=18, decimal_places=3, min_value=0, required=False, allow_null=True)
    AasariTaggingPcs = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    AasariTaggingWeight = serializers.DecimalField(max_digits=18, decimal_places=3, min_value=0, required=False, allow_null=True)
    CompanyName = serializers.CharField(max_length=100, required=False, allow_null=True, allow_blank=True)
    Remarks = serializers.CharField(max_length=500, required=False, allow_null=True, allow_blank=True)

    def validate_Product(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Product is required.")
        return value


class CoinDollarNonTaggedFilterSerializer(serializers.Serializer):
    product = serializers.CharField(required=False, allow_blank=True, max_length=100)
    subProduct = serializers.CharField(required=False, allow_blank=True, max_length=150)

    def validate(self, attrs):
        for field_name in ("product", "subProduct"):
            if field_name in attrs:
                attrs[field_name] = attrs[field_name].strip()
        return attrs


class CoinDollarNonTaggedRecordSerializer(CoinDollarNonTaggedInputSerializer):
    CoinDollarNonTaggedID = serializers.IntegerField(min_value=1)
    OpeningPcs = serializers.IntegerField()
    OpeningWeight = serializers.DecimalField(max_digits=18, decimal_places=3)
    ClosingPcs = serializers.IntegerField()
    ClosingWeight = serializers.DecimalField(max_digits=18, decimal_places=3)


class AasariNonTaggedConsolidatedFilterSerializer(serializers.Serializer):
    asOnDate = serializers.DateField(input_formats=["%Y-%m-%d"])
