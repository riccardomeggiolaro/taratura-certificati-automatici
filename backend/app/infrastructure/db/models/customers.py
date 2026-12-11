import uuid

from sqlalchemy import Boolean, Computed, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, Entity


class Customer(Entity, Base):
    __tablename__ = "customers"
    code: Mapped[str] = mapped_column(String(30), unique=True)
    business_name: Mapped[str] = mapped_column(String(255))
    vat_number: Mapped[str | None] = mapped_column(String(50), index=True)
    website: Mapped[str | None] = mapped_column(String(255))
    tax_code: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(255))
    pec: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(50))
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    custom_fields: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "to_tsvector('italian', coalesce(code,'') || ' ' || coalesce(business_name,'') || ' ' ||"
            " coalesce(vat_number,'') || ' ' || coalesce(notes,''))",
            persisted=True,
        ),
    )
    sites: Mapped[list["CustomerSite"]] = relationship(back_populates="customer", lazy="selectin")
    contacts: Mapped[list["CustomerContact"]] = relationship(back_populates="customer", lazy="selectin")

    __table_args__ = (Index("ix_customers_search", "search_vector", postgresql_using="gin"),)


class CustomerSite(Entity, Base):
    __tablename__ = "customer_sites"
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id"), index=True)
    code: Mapped[str | None] = mapped_column(String(30), unique=True)  # es. SED-00001
    site_type: Mapped[str | None] = mapped_column(String(1))  # L = sede principale/legale, S = secondaria
    name: Mapped[str] = mapped_column(String(255))  # nome registrato
    address: Mapped[str | None] = mapped_column(String(255))
    city: Mapped[str | None] = mapped_column(String(100))
    province: Mapped[str | None] = mapped_column(String(20))
    zip_code: Mapped[str | None] = mapped_column(String(10))
    country: Mapped[str] = mapped_column(String(2), default="IT")
    vat_number: Mapped[str | None] = mapped_column(String(50))
    phone: Mapped[str | None] = mapped_column(String(100))
    fax: Mapped[str | None] = mapped_column(String(50))
    email: Mapped[str | None] = mapped_column(String(255))  # anche più indirizzi separati
    manager: Mapped[str | None] = mapped_column(String(150))  # responsabile
    notes: Mapped[str | None] = mapped_column(Text)
    is_main: Mapped[bool] = mapped_column(Boolean, default=False)
    customer: Mapped[Customer] = relationship(back_populates="sites", lazy="joined")

    @property
    def customer_code(self) -> str | None:
        return self.customer.code if self.customer else None

    @property
    def customer_name(self) -> str | None:
        return self.customer.business_name if self.customer else None


class CustomerContact(Entity, Base):
    __tablename__ = "customer_contacts"
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id"), index=True)
    site_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("customer_sites.id"))
    full_name: Mapped[str] = mapped_column(String(150))
    job_title: Mapped[str | None] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(50))
    receives_notifications: Mapped[bool] = mapped_column(Boolean, default=True)
    customer: Mapped[Customer] = relationship(back_populates="contacts")
