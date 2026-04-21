import csv
from master.models import Country
# from master.models import OrgStatus
from django.utils.text import slugify
from django.db import transaction
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run():
    file_path = os.path.join(BASE_DIR, "scripts/country_data.csv")
    countries = Country.objects.all()
    countries_dt = {country.slug:country for country in countries}
    with open(file_path, "r") as file:
        reader = csv.reader(file)
        next(reader)  # Skip the header row if it exists

        with transaction.atomic():
            for row in reader:
                iso_2 = row[1]
                iso_3 = row[2]
                country_name = row[3]
                country_code = row[4]
                slug = slugify(country_name)
                
                ex_country = countries_dt.get(slug)
                if ex_country:
                    ex_country.iso_2=iso_2
                    ex_country.iso_3=iso_3
                    ex_country.save()

                else:
                    instance = Country(
                        iso_2=iso_2,
                        iso_3=iso_3,
                        country_name=country_name,
                        country_code=country_code,
                    )
                    instance.save()
