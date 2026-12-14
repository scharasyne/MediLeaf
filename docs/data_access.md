# Data access and provenance

The public repository carries the pipeline, source URLs, content hashes, product mappings, and review metadata. Third-party full-text PDFs and JSON are kept in the local checkout. The corpus combines manufacturer leaflets distributed through several regulators and compendia, including sources that restrict recirculation or database use.

- [Datapharm electronic medicines compendium usage terms](https://www.medicines.org.uk/emc/privacy-notice-and-legal)
- [HPRA website terms of use](https://www.hpra.ie/terms-of-use)
- [Philippine FDA circular on publication of product inserts and patient leaflets](https://www.fda.gov.ph/fda-circular-no-2023-008-guidelines-on-the-publishing-of-package-insert-and-patient-information-leaflet-of-registered-drug-products-in-the-food-and-drug-administration-fda-verification-portal-sys/)

Use the source URLs and SHA-256 hashes in the [PDF inventory](../data/manifests/pdf_inventory.csv) to identify each release file. The [source collection index](../data/manifests/source_collections.csv) preserves the original paths and collection memberships, including repeated files and superseded versions. An empty source URL means the local review did not record a verified external URL for that copy.

The [Step 3 snapshot](../data/manifests/step3_snapshot.json) records the original frozen identity and digest. The [leaflet catalog](../data/manifests/leaflet_catalog.json) maps those same files to their deduplicated paths in this checkout.

Page flags identify extraction work awaiting review. The direct track includes material outside the Philippine OTC research scope. Clinical validation remains pending.
