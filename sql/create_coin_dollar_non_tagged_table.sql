USE [CustomReport];
GO

IF OBJECT_ID(N'dbo.CoinDollarNonTagged', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.CoinDollarNonTagged
    (
        CoinDollarNonTaggedID INT IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_CoinDollarNonTagged PRIMARY KEY,
        DelievaryDate DATE NOT NULL,
        Product NVARCHAR(100) NOT NULL
            CONSTRAINT DF_CoinDollarNonTagged_Product DEFAULT (N'Coin Dollar'),
        SubProduct NVARCHAR(150) NULL,
        OpeningPcs INT NOT NULL CONSTRAINT DF_CoinDollarNonTagged_OpeningPcs DEFAULT (0),
        OpeningWeight DECIMAL(18,3) NOT NULL CONSTRAINT DF_CoinDollarNonTagged_OpeningWeight DEFAULT (0),
        SupplierReciptPcs INT NOT NULL CONSTRAINT DF_CoinDollarNonTagged_SupplierReciptPcs DEFAULT (0),
        SupplierReciptWeight DECIMAL(18,3) NOT NULL CONSTRAINT DF_CoinDollarNonTagged_SupplierReciptWeight DEFAULT (0),
        SaleReturnReciptPcs INT NOT NULL CONSTRAINT DF_CoinDollarNonTagged_SaleReturnReciptPcs DEFAULT (0),
        SaleReturnReciptWeight DECIMAL(18,3) NOT NULL CONSTRAINT DF_CoinDollarNonTagged_SaleReturnReciptWeight DEFAULT (0),
        KVCoinReciptPcs INT NOT NULL CONSTRAINT DF_CoinDollarNonTagged_KVCoinReciptPcs DEFAULT (0),
        KVCoinReciptWeight DECIMAL(18,3) NOT NULL CONSTRAINT DF_CoinDollarNonTagged_KVCoinReciptWeight DEFAULT (0),
        SupplierTaggingPcs INT NOT NULL CONSTRAINT DF_CoinDollarNonTagged_SupplierTaggingPcs DEFAULT (0),
        SupplierTaggingWeight DECIMAL(18,3) NOT NULL CONSTRAINT DF_CoinDollarNonTagged_SupplierTaggingWeight DEFAULT (0),
        AasariTaggingPcs INT NOT NULL CONSTRAINT DF_CoinDollarNonTagged_AasariTaggingPcs DEFAULT (0),
        AasariTaggingWeight DECIMAL(18,3) NOT NULL CONSTRAINT DF_CoinDollarNonTagged_AasariTaggingWeight DEFAULT (0),
        ClosingPcs INT NOT NULL CONSTRAINT DF_CoinDollarNonTagged_ClosingPcs DEFAULT (0),
        ClosingWeight DECIMAL(18,3) NOT NULL CONSTRAINT DF_CoinDollarNonTagged_ClosingWeight DEFAULT (0),
        CompanyName NVARCHAR(100) NULL,
        Remarks NVARCHAR(500) NULL
    );
END;
GO

IF OBJECT_ID(N'dbo.CoinDollarNonTagged', N'U') IS NOT NULL
   AND NOT EXISTS (
       SELECT 1 FROM sys.indexes
       WHERE object_id = OBJECT_ID(N'dbo.CoinDollarNonTagged')
         AND name = N'IX_CoinDollarNonTagged_Date_Product_SubProduct_ID'
   )
BEGIN
    CREATE INDEX IX_CoinDollarNonTagged_Date_Product_SubProduct_ID
        ON dbo.CoinDollarNonTagged (DelievaryDate, Product, SubProduct, CoinDollarNonTaggedID);
END;
GO
