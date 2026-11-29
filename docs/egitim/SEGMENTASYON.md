# Eğitim sahası segmentasyonu

LLM müşteri sahası (`learn/cycle.py`). Kaynak raporlar bu klasörde (`cycle_*.md`).

## 115–117. turlar · 1.500 görülmemiş müşteri (simülatör kayma hatası düzeltildikten sonra)

### Segment

| Segment | Müşteri | Teklif | Satış | Teklif→satış | Ciro |
|---|---|---|---|---|---|
| founder | 600 | 545 | 279 | %51.2 | $87,464 |
| investor | 224 | 197 | 81 | %41.1 | $37,123 |
| operator | 365 | 336 | 137 | %40.8 | $25,181 |
| student | 311 | 283 | 98 | %34.6 | $8,722 |

### Bölge

| Bölge | Müşteri | Teklif | Satış | Teklif→satış | Ciro |
|---|---|---|---|---|---|
| US | 808 | 727 | 308 | %42.4 | $82,682 |
| EU | 560 | 506 | 230 | %45.5 | $59,641 |
| OTHER | 132 | 128 | 57 | %44.5 | $16,167 |

### Bilet

| Bilet | Müşteri | Teklif | Satış | Teklif→satış | Ciro |
|---|---|---|---|---|---|
| pass_founder | 477 | 477 | 251 | %52.6 | $79,690 |
| pass_community | 466 | 466 | 187 | %40.1 | $37,687 |
| pass_investor | 135 | 135 | 59 | %43.7 | $32,391 |
| pass_student | 283 | 283 | 98 | %34.6 | $8,722 |
| teklif yok | 139 | 0 | 0 | %0.0 | $0 |

### İlgi seviyesi

| İlgi seviyesi | Müşteri | Teklif | Satış | Teklif→satış | Ciro |
|---|---|---|---|---|---|
| 5 çok ilgili | 461 | 454 | 216 | %47.6 | $55,918 |
| 4 ilgili | 355 | 346 | 146 | %42.2 | $40,207 |
| 3 orta | 337 | 323 | 150 | %46.4 | $38,578 |
| 2 ilgisiz | 177 | 162 | 62 | %38.3 | $18,303 |
| 1 çok ilgisiz | 81 | 76 | 21 | %27.6 | $5,482 |
| - | 89 | 0 | 0 | %0.0 | $0 |

### Kanal

| Kanal | Müşteri | Teklif | Satış | Teklif→satış | Ciro |
|---|---|---|---|---|---|
| voice | 1175 | 1131 | 480 | %42.4 | $126,922 |
| whatsapp | 222 | 211 | 106 | %50.2 | $29,985 |
| email | 20 | 19 | 9 | %47.4 | $1,583 |
| - | 83 | 0 | 0 | %0.0 | $0 |

## 1.000'lik doğrulama koşusu · seed 1000 (kayma hatası düzeltilmeden ÖNCE; oranlar ~10–13 puan düşük)

### Segment

| Segment | Müşteri | Teklif | Satış | Teklif→satış | Ciro |
|---|---|---|---|---|---|
| founder | 382 | 351 | 133 | %37.9 | $40,306 |
| investor | 168 | 155 | 51 | %32.9 | $25,508 |
| operator | 247 | 222 | 63 | %28.4 | $11,999 |
| student | 203 | 190 | 38 | %20.0 | $3,382 |

### Bölge

| Bölge | Müşteri | Teklif | Satış | Teklif→satış | Ciro |
|---|---|---|---|---|---|
| US | 541 | 497 | 138 | %27.8 | $38,457 |
| EU | 353 | 322 | 110 | %34.2 | $28,977 |
| OTHER | 106 | 99 | 37 | %37.4 | $13,761 |

### Bilet

| Bilet | Müşteri | Teklif | Satış | Teklif→satış | Ciro |
|---|---|---|---|---|---|
| pass_founder | 300 | 300 | 119 | %39.7 | $36,757 |
| pass_investor | 112 | 112 | 44 | %39.3 | $24,156 |
| pass_community | 316 | 316 | 84 | %26.6 | $16,900 |
| pass_student | 190 | 190 | 38 | %20.0 | $3,382 |
| teklif yok | 82 | 0 | 0 | %0.0 | $0 |

### İlgi seviyesi

| İlgi seviyesi | Müşteri | Teklif | Satış | Teklif→satış | Ciro |
|---|---|---|---|---|---|
| 5 çok ilgili | 259 | 256 | 106 | %41.4 | $30,865 |
| 3 orta | 235 | 231 | 68 | %29.4 | $19,602 |
| 4 ilgili | 217 | 216 | 67 | %31.0 | $18,390 |
| 2 ilgisiz | 140 | 131 | 29 | %22.1 | $8,475 |
| 1 çok ilgisiz | 86 | 84 | 15 | %17.9 | $3,864 |
| - | 63 | 0 | 0 | %0.0 | $0 |

### Kanal

| Kanal | Müşteri | Teklif | Satış | Teklif→satış | Ciro |
|---|---|---|---|---|---|
| voice | 805 | 786 | 249 | %31.7 | $71,173 |
| whatsapp | 128 | 126 | 35 | %27.8 | $9,773 |
| email | 6 | 6 | 1 | %16.7 | $249 |
| - | 61 | 0 | 0 | %0.0 | $0 |

