USE [CustomReport];
GO

IF OBJECT_ID(N'dbo.AasariWiseNonTagged', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.AasariWiseNonTagged
    (
        AasariNonTaggedID INT IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_AasariWiseNonTagged PRIMARY KEY,
        DelievaryDate DATE NOT NULL,
        Product NVARCHAR(100) NULL,
        SubProduct NVARCHAR(150) NULL,
        OpeningPcs INT NOT NULL CONSTRAINT DF_AasariWiseNonTagged_OpeningPcs DEFAULT (0),
        OpeningWeight DECIMAL(18,3) NOT NULL CONSTRAINT DF_AasariWiseNonTagged_OpeningWeight DEFAULT (0),
        SupplierReciptPcs INT NOT NULL CONSTRAINT DF_AasariWiseNonTagged_SupplierReciptPcs DEFAULT (0),
        SupplierReciptWeight DECIMAL(18,3) NOT NULL CONSTRAINT DF_AasariWiseNonTagged_SupplierReciptWeight DEFAULT (0),
        AasariReciptPcs INT NOT NULL CONSTRAINT DF_AasariWiseNonTagged_AasariReciptPcs DEFAULT (0),
        AasariReciptWeight DECIMAL(18,3) NOT NULL CONSTRAINT DF_AasariWiseNonTagged_AasariReciptWeight DEFAULT (0),
        LotDate DATE NULL,
        SupplierTaggingPcs INT NOT NULL CONSTRAINT DF_AasariWiseNonTagged_SupplierTaggingPcs DEFAULT (0),
        SupplierTaggingWeight DECIMAL(18,3) NOT NULL CONSTRAINT DF_AasariWiseNonTagged_SupplierTaggingWeight DEFAULT (0),
        AasariTaggingPcs INT NOT NULL CONSTRAINT DF_AasariWiseNonTagged_AasariTaggingPcs DEFAULT (0),
        AasariTaggingWeight DECIMAL(18,3) NOT NULL CONSTRAINT DF_AasariWiseNonTagged_AasariTaggingWeight DEFAULT (0),
        ClosingPcs INT NOT NULL CONSTRAINT DF_AasariWiseNonTagged_ClosingPcs DEFAULT (0),
        ClosingWeight DECIMAL(18,3) NOT NULL CONSTRAINT DF_AasariWiseNonTagged_ClosingWeight DEFAULT (0),
        CompanyName NVARCHAR(100) NULL,
        Remarks NVARCHAR(500) NULL
    );
END;
GO

IF EXISTS (
    SELECT 1 FROM sys.key_constraints
    WHERE parent_object_id = OBJECT_ID(N'dbo.AasariWiseNonTagged')
      AND name = N'UQ_AasariWiseNonTagged_DelievaryDate'
)
BEGIN
    ALTER TABLE dbo.AasariWiseNonTagged
        DROP CONSTRAINT UQ_AasariWiseNonTagged_DelievaryDate;
END;
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE object_id = OBJECT_ID(N'dbo.AasariWiseNonTagged')
      AND name = N'IX_AasariWiseNonTagged_DelievaryDate_ID'
)
BEGIN
    CREATE INDEX IX_AasariWiseNonTagged_DelievaryDate_ID
        ON dbo.AasariWiseNonTagged (DelievaryDate, AasariNonTaggedID);
END;
GO
