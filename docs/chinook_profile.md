# Chinook data profile

Owner: Avila. Profiled from `data/chinook.sqlite` (release v1.4.5, sha256 prefix `bdf635be69850bd3`).
Regenerate after any data change; the numbers below are what the gold set assumes.

## Key facts

- 11 tables, 2,240 invoice lines on 412 invoices from 59 customers in 24 countries.
- Invoice dates run from **2009-01-01 to 2013-12-22**. There is no data after 2013, so "last quarter" or "this year" must be anchored to the data end (Q4 2013), or the app must ask.
- Revenue: `SUM(InvoiceLine.UnitPrice * Quantity)` = `SUM(Invoice.Total)` = **2,328.60**. Both definitions agree on this database; the glossary must still name one.
- Every `Quantity` is 1; unit prices are only 0.99 or 1.99.
- Revenue by year: 2009 449.46 · 2010 481.45 · 2011 469.58 · 2012 477.53 · 2013 450.58.
- `InvoiceDate` is stored as TEXT (`YYYY-MM-DD HH:MM:SS`); date filters must use string ranges or `strftime`.
- Two different playlists are both named "Music" (ids 1 and 8): group by id, not by name.
- 1,519 of 3,503 tracks (43%) were never sold.

## Tables, rows and missing values

| Table | Rows | Columns | Columns with NULLs (count) |
|---|---|---|---|
| Album | 347 | 3 | — |
| Artist | 275 | 2 | — |
| Customer | 59 | 13 | Company (49), State (29), PostalCode (4), Phone (1), Fax (47) |
| Employee | 8 | 15 | ReportsTo (1) |
| Genre | 25 | 2 | — |
| Invoice | 412 | 9 | BillingState (202), BillingPostalCode (28) |
| InvoiceLine | 2,240 | 5 | — |
| MediaType | 5 | 2 | — |
| Playlist | 18 | 2 | — |
| PlaylistTrack | 8,715 | 2 | — |
| Track | 3,503 | 9 | Composer (978) |

Missing values stay NULL in VeriQuery and are shown as "missing", never as 0 or an empty string. Columns most likely to trip an LLM: `Track.Composer` (28% NULL), `Invoice.BillingState` (49% NULL), `Customer.Company` (83% NULL).

## Relationships (declared foreign keys)

| From | To |
|---|---|
| Album.ArtistId | Artist.ArtistId |
| Customer.SupportRepId | Employee.EmployeeId |
| Employee.ReportsTo | Employee.EmployeeId |
| Invoice.CustomerId | Customer.CustomerId |
| InvoiceLine.TrackId | Track.TrackId |
| InvoiceLine.InvoiceId | Invoice.InvoiceId |
| PlaylistTrack.TrackId | Track.TrackId |
| PlaylistTrack.PlaylistId | Playlist.PlaylistId |
| Track.MediaTypeId | MediaType.MediaTypeId |
| Track.GenreId | Genre.GenreId |
| Track.AlbumId | Album.AlbumId |

Join paths used most often:
- Revenue by genre/artist/album: `InvoiceLine → Track → Genre` / `→ Album → Artist`
- Revenue by customer, country or agent: `Invoice → Customer → Employee (SupportRepId)`
- Time filters always come from `Invoice.InvoiceDate`, so line-level questions also join `Invoice`.

## Ambiguities to cover in the glossary (Week 3)

| Term | Why it is ambiguous | Proposed handling |
|---|---|---|
| revenue / sales | invoice total vs line amount (equal here, but not in general) | Glossary: net revenue = SUM(UnitPrice × Quantity) |
| last quarter / this year | data ends 2013-12-22 | Anchor to data end, show the assumption |
| country | customer country vs billing country | Default billing country, show the assumption |
| best-selling | units vs revenue | Ask |
| customer value | total spend vs average invoice | Ask |
