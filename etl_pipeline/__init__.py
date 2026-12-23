"""A small, honest ETL pipeline: CSV -> clean/validate -> SQLite or Azure SQL.

Built locally as a portfolio project. Nothing in this package connects to
Azure unless the Azure SQL load target is explicitly selected and a
connection string is supplied through the environment.
"""

__all__ = ["__version__"]
__version__ = "0.1.0"
