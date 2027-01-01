from django.urls import path
from .views import *
from .api_views import AasariNonTaggedAPI, AasariNonTaggedConsolidatedReportAPI, CoinDollarNonTaggedAPI, GoldEstimateAPI, GoldEstimateKPadAvailabilityAPI, GoldEstimateMultipleAPI, NonTaggedAPI, NonTaggedConsolidatedReportAPI, NonTaggedMonthWiseReportAPI, SilverEstimateAPI

urlpatterns = [
    path('', home, name="home"),
    path('ownerHandStockReport', ownerHandStockReport, name="ownerHandStockReport"),
    path('trayPieceChainStockReport', trayPieceChainStockReport, name="trayPieceChainStockReport"),
    path('ownerHandChainStockReport', ownerHandChainStockReport, name="ownerHandChainStockReport"),
    path('api/reports/owner-hand-chain-stock/', ownerHandChainStockReportData, name="ownerHandChainStockReportData"),
    path('trayAndOwnerChainStockReport', trayAndOwnerChainStockReport, name="trayAndOwnerChainStockReport"),
    path('chainSizeReport', chainSizeReport, name="chainSizeReport"),
    path('dateAndSupplierWiseChainSaleReport/', dateAndSupplierWiseChainSaleReport, name="dateAndSupplierWiseChainSaleReport"),


    # Login related pages:
    path('login/', login_view, name='login'),
    path('logout/', logout_view),


    # Purity related pages:
    path('ornamentWastageMaster/', ornamentWastageMaster, name="ornamentWastageMaster"),
    path('ornamentPurityFormReport/', ornamentPurityFormReport, name="ornamentPurityFormReport"),
    path('api/purity/wastage/', addOrnamentWastageMaster, name="addOrnamentWastageMaster"),
    path('api/purity/wastage/update/', updateOrnamentWastageMaster, name="updateOrnamentWastageMaster"),
    path('api/purity/wastage/delete/', deleteOrnamentWastageMaster, name="deleteOrnamentWastageMaster"),
    path("api/purity/products/", get_products, name="getProductsApi"),
    path("api/purity/ornaments/", get_ornaments, name="getOrnamentsApi"),
    path("api/purity/delete/", deleteOrnamentPurity, name="deleteOrnamentPurity"),
    path("api/purity/submit/", submitOrnamentPurityForm, name="submitOrnamentPurityForm"),


    # Non-Tagged related pages:
    path('nonTaggedFormReport/', nonTaggedFormReport, name="nonTaggedFormReport"),
    path('supplierNonTaggedConsolidatedReport/', supplierNonTaggedConsolidatedReport, name="supplierNonTaggedConsolidatedReport"),
    path('nonTaggedItemMonthWise/', nonTaggedItemMonthWise, name="nonTaggedItemMonthWise"),
    path("api/non-tagged/", NonTaggedAPI.as_view(), name="nonTaggedApi"),
    path("api/non-tagged/consolidated/", NonTaggedConsolidatedReportAPI.as_view(), name="nonTaggedConsolidatedApi"),
    path("api/non-tagged/month-wise/", NonTaggedMonthWiseReportAPI.as_view(), name="nonTaggedMonthWiseApi"),
    path("api/non-tagged/<int:record_id>/", NonTaggedAPI.as_view(), name="nonTaggedDetailApi"),
    path('aasariNonTaggedFormReport/', aasariNonTaggedFormReport, name="aasariNonTaggedFormReport"),
    path("api/aasari-non-tagged/", AasariNonTaggedAPI.as_view(), name="aasariNonTaggedApi"),
    path("api/aasari-non-tagged/<int:record_id>/", AasariNonTaggedAPI.as_view(), name="aasariNonTaggedDetailApi"),
    path('aasariNonTaggedConsolidatedReport/', aasariNonTaggedConsolidatedReport, name="aasariNonTaggedConsolidatedReport"),
    path("api/aasari-non-tagged/consolidated/", AasariNonTaggedConsolidatedReportAPI.as_view(), name="aasariNonTaggedConsolidatedApi"),
    path('coinDollarNonTaggedFormReport/', coinDollarNonTaggedFormReport, name="coinDollarNonTaggedFormReport"),
    path("api/coin-dollar-non-tagged/", CoinDollarNonTaggedAPI.as_view(), name="coinDollarNonTaggedApi"),
    path("api/coin-dollar-non-tagged/<int:record_id>/", CoinDollarNonTaggedAPI.as_view(), name="coinDollarNonTaggedDetailApi"),

    # Office related pages:
    path("employeeTimeSheetManagement/", employeeTimeSheetManagement, name="employeeTimeSheetManagement"),
    path("adminTimeSheetManagement/", adminTimeSheetManagement, name="adminTimeSheetManagement"),

    # Estimate pages:
    path("goldEstimateForm/", goldEstimateForm, name="goldEstimateForm"),
    path("goldEstimateMultipleForm/", goldEstimateMultipleForm, name="goldEstimateMultipleForm"),
    path("silverEstimateForm/", silverEstimateForm, name="silverEstimateForm"),
    path("goldEstimateReport/", goldEstimateReport, name="goldEstimateReport"),
    path("silverEstimateReport/", silverEstimateReport, name="silverEstimateReport"),
    path("api/estimates/gold/", GoldEstimateAPI.as_view(), name="goldEstimateCreateApi"),
    path("api/estimates/gold/kpad-availability/", GoldEstimateKPadAvailabilityAPI.as_view(), name="goldEstimateKPadAvailabilityApi"),
    path("api/estimates/gold/multiple/", GoldEstimateMultipleAPI.as_view(), name="goldEstimateMultipleCreateApi"),
    path("api/estimates/gold/<int:estimate_id>/", GoldEstimateAPI.as_view(), name="goldEstimateDetailApi"),
    path("api/estimates/silver/", SilverEstimateAPI.as_view(), name="silverEstimateCreateApi"),
    path("api/estimates/silver/<int:estimate_id>/", SilverEstimateAPI.as_view(), name="silverEstimateDetailApi"),
]
