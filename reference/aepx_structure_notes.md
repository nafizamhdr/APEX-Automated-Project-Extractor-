# aepx Structure Notes — Sprint 0 Output
*Hasil analisis file `sample.aepx` dari Adobe After Effects 2026*
*Dibuat: 4 Mei 2026 — Digunakan oleh Sprint 3 (aepx_generator.py)*

---

## 1. Root Structure

```xml
<?xml version="1.0" encoding="UTF-8"?>
<AfterEffectsProject xmlns="http://www.adobe.com/products/aftereffects"
                     majorVersion="1" minorVersion="0">
    <svap bdata="..."/>        <!-- save point / version stamp -->
    <head bdata="..."/>        <!-- project header -->
    <nhed bdata="..."/>        <!-- new header (fps + duration info) -->
    <nnhd bdata="..."/>        <!-- another header variant -->
    <adfr bdata="..."/>        <!-- audio frame rate -->
    <Pefl/>                    <!-- plugin effects list (empty if none) -->
    <gpuG>...</gpuG>           <!-- GPU GUID -->
    <sfnm>                     <!-- "Solids" folder name -->
        <string>Solids</string>
        <sfid bdata="..."/>
    </sfnm>
    <mrid bdata="..."/>        <!-- media render ID -->
    <ProjectXMPMetadata>       <!-- XMP metadata CDATA block -->
        <![CDATA[...]]>
    </ProjectXMPMetadata>
    <ExEn>                     <!-- expression engine -->
        <string>javascript-1.0</string>
    </ExEn>
    <Fold>                     <!-- main project folder -->
        <Item>...</Item>       <!-- COMPOSITION item -->
        <FEE>...</FEE>         <!-- timeline/folder expansion state -->
        ...
        <Item>                 <!-- Solids folder item -->
            <Sfdr>
                <Item>...</Item>  <!-- individual solid footages -->
            </Sfdr>
        </Item>
    </Fold>
    <wsns bdata="..."/>        <!-- workspace name size -->
    <wsnm bdata="..."/>        <!-- workspace name (hex-encoded) -->
    <LSIf>...</LSIf>           <!-- layer size info -->
    <LRdr>...</LRdr>           <!-- layer render data -->
    <PTRE>...</PTRE>           <!-- project tree -->
</AfterEffectsProject>
```

---

## 2. Composition Item (`<Item>` in `<Fold>`)

```xml
<Item>
    <iide bdata="01000000"/>    <!-- item ID (little-endian uint32) -->
    <idpc bdata="..."/>         <!-- item parent/child pointer -->
    <idta bdata="..."/>         <!-- item data (type, flags) -->
    <string>COMP_NAME</string>  <!-- ← nama komposisi, human-readable -->
    <dats>
        <numS><string>0</string></numS>
    </dats>
    <cdta bdata="..."/>         <!-- COMPOSITION SETTINGS (lihat §2.1) -->
    <cdrp bdata="01"/>
    <comr bdata="00"/>
    <PRin>...</PRin>            <!-- renderer settings -->
    <Layr>...</Layr>            <!-- layer pertama (top-most in stack) -->
    <Layr>...</Layr>            <!-- layer kedua, dst. -->
    <DLay>...</DLay>            <!-- Default camera layer -->
    <SLay>...</SLay>            <!-- Scene view layers (Front/Left/Top/etc.) -->
    <CLay>...</CLay>            <!-- Custom view layers -->
    <SecL>...</SecL>            <!-- Markers layer -->
    <Gide>...</Gide>            <!-- Guide data -->
</Item>
```

### 2.1 Composition Settings — `<cdta>` bdata Layout

Field yang **terbukti** dari file sample (720×720, 30fps, 5 detik):

| Byte offset | Hex value | Nilai | Keterangan |
|---|---|---|---|
| 134–135 | `02d0` | **720** | Width (pixels) |
| 136–137 | `02d0` | **720** | Height (pixels) |
| 141 | `01` | 1 | pixel aspect flag |
| Header `nhed` byte 12 | `1e` | **30** | Frame rate (fps) |

> ⚠️ **Catatan implementasi**: Struktur `cdta` sebagian besar binary. Untuk Sprint 3,
> kita **tidak perlu decode cdta secara manual**. Gunakan template `comp.aepx.j2`
> yang sudah berisi cdta dari file sample ini, lalu ganti nilai yang relevan.

### 2.2 Nilai cdta dari sample (720×720, 30fps, 5 detik) — SALIN VERBATIM

```
cdta bdata="000100010000032000005da800000000000002580000000000005da80000000000000258ffffffff000002580001d4c000005da80000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002d002d0000000010000000100000000001df852000000000000000000000bb5000000b400000168ffffffa60000016800000000000000000000008000000010"
```

---

## 3. Layer Types

| XML Tag | Jenis Layer | Kapan Muncul |
|---|---|---|
| `<Layr>` | Regular layer (solid, text, footage, shape) | Setiap layer user-created |
| `<DLay>` | Default camera | Selalu ada dalam comp 3D |
| `<SLay>` | Scene view (Front/Left/Top/Back/Right/Bottom) | Selalu ada |
| `<CLay>` | Custom view 1/2/3 | Selalu ada |
| `<SecL>` | Section/Markers layer | Selalu ada |

**Untuk project kita (Sprint 3), kita hanya generate `<Layr>` elements.**
`DLay`, `SLay`, `CLay`, `SecL` disalin verbatim dari template.

---

## 4. Layer Structure — `<Layr>`

```xml
<Layr>
    <ldta bdata="..."/>         <!-- Layer data: ID, in/out points, flags -->
    <string>LAYER_NAME</string> <!-- ← nama layer, human-readable -->
    <tdgp>                      <!-- Transform/Properties Group (lihat §4.1) -->
        ...
    </tdgp>
    <Gide>                      <!-- Guide data (salin dari template) -->
        <gdta bdata="..."/>
        <list>...</list>
    </Gide>
</Layr>
```

### 4.1 `<ldta>` — Layer Data Fields

Dari sample, layer solid pertama:
```
ldta = "0000000f 00020000 00000001 00000000 00005da8
         0000000000005da8 0001d4c0 00005da8 00000007
         ..."
```

| Field | Offset (bytes) | Nilai hex | Keterangan |
|---|---|---|---|
| Layer index | 0–3 | `0000000f` | Index layer dalam comp |
| Layer type | 4–5 | `0002` | 0x0002 = regular layer |
| In point | 8–11 | `00000000` | Start frame (ticks) |
| Out point | 12–15 | `00005da8` | End frame (ticks) = durasi comp |
| Duration | 16–19 | `0001d4c0` | Layer duration |
| Layer name length | varies | | Diikuti `<string>` tag |

---

## 5. Property System — `<tdgp>` dan `<tdmn>`

Semua property AE direpresentasikan sebagai **named property groups**. 
Nama property di-encode sebagai hex dalam `<tdmn bdata="...">`.

### 5.1 Property Name Lookup Table (WAJIB untuk Sprint 3)

| `<tdmn>` bdata (hex) | Nama Property AE | Keterangan |
|---|---|---|
| `41444245205472616e73666f726d2047726f7570` | **ADBE Transform Group** | Container untuk semua transform |
| `4144424520416e63686f7220506f696e74` | ADBE Anchor Point | Titik pivot (default: center) |
| `4144424520506f736974696f6e` | **ADBE Position** | Position (X, Y) |
| `4144424520506f736974696f6e5f30` | ADBE Position_0 | Position X (separated) |
| `4144424520506f736974696f6e5f31` | ADBE Position_1 | Position Y (separated) |
| `41444245205363616c65` | **ADBE Scale** | Scale (X%, Y%) |
| `41444245204f7269656e746174696f6e` | ADBE Orientation | 3D orientation |
| `4144424520526f74617465205a` | ADBE Rotate Z | Rotation Z (2D rotation) |
| `41444245204f706163697479` | **ADBE Opacity** | Opacity (0–100) |
| `41444245204c61796572205374796c6573` | ADBE Layer Styles | Layer styles container |
| `414442452047726f757020456e64` | ADBE Group End | **WAJIB** menutup setiap group |
| `41444245204d61736b20506172616465` | ADBE Mask Parade | Container mask |
| `41444245204d61736b2041746f6d` | ADBE Mask Atom | Individual mask |
| `414442452054696d652052656d617070696e67` | ADBE Time Remapping | Time remap |
| `4144424520546578742050726f706572746965730000` | ADBE Text Properties | Text layer properties |
| `41444245205465787420446f63756d656e74` | ADBE Text Document | Text content |
| `4144424520417564696f2047726f7570` | ADBE Audio Group | Audio properties |
| `4144424520456e7669722041707065617220696e205265666c656374` | ADBE Envir Appear in Reflect | Material option |

### 5.2 Property Group Struktur

```xml
<tdgp>
    <tdsb bdata="00000001"/>    <!-- group state/visibility flags -->
    <tdsn>
        <string>-_0_/-</string> <!-- internal group name (gunakan nilai ini verbatim) -->
    </tdsn>
    <tdmn bdata="[PROP_NAME_HEX]"/>  <!-- property identifier -->
    
    <!-- property value OR nested groups -->
    <tdbs>...</tdbs>            <!-- property dengan keyframe data -->
    <!-- ATAU -->
    <tdgp>...</tdgp>            <!-- nested sub-group -->
    
    <!-- WAJIB: tutup setiap group dengan ADBE Group End -->
    <tdmn bdata="414442452047726f757020456e640000000000000000000000000000000000000000000000000000"/>
</tdgp>
```

---

## 6. Keyframe Data — `<tdbs>` dan `<list>`

### 6.1 Property Tanpa Keyframe (Static Value)

```xml
<tdbs>
    <tdsb bdata="00000001"/>
    <tdsn><string>-_0_/-</string></tdsn>
    <tdb4 bdata="db990003000f..."/>   <!-- property metadata -->
    <cdat bdata="[VALUE_HEX]"/>       <!-- nilai statis (IEEE754 big-endian) -->
    <!-- tdum/tduM = min/max value range (opsional) -->
    <tdum bdata="0000000000000000"/>
    <tduM bdata="4059000000000000"/>  <!-- 0x4059 = 100.0 untuk opacity -->
</tdbs>
```

### 6.2 Property Dengan Keyframe (Animated)

```xml
<tdbs>
    <tdsb bdata="00000001"/>
    <tdsn><string>-_0_/-</string></tdsn>
    <tdb4 bdata="db990001000000000001ffff..."/>  <!-- metadata (animated=0x0001) -->
    <list>
        <lhd3 bdata="[HEADER]"/>   <!-- keyframe list header -->
        <ldat bdata="[KF_DATA]"/>  <!-- keyframe data (lihat §6.3) -->
    </list>
    <tdum bdata="0000000000000000"/>
    <tduM bdata="4059000000000000"/>
</tdbs>
```

### 6.3 Keyframe Data Format (`ldat`)

Setiap keyframe dalam `ldat` memiliki format **80 bytes per keyframe** (dari analisis sample):

```
[4 bytes: timestamp_ticks (big-endian uint32)]
[2 bytes: interpolation type]
[2 bytes: flags]
[4 bytes: unknown]
...
[8 bytes: value (IEEE754 double, big-endian)]
...
```

**Timing**: AE menggunakan ticks. Dari sample analysis:
- Keyframe 1 timestamp: `00011940` = 72,000 ticks ≈ 3 detik
- Keyframe 2 timestamp: `00017700` = 96,000 ticks ≈ 4 detik
- **Ticks per detik = 24,000** (untuk komposisi 30fps di AE 2026)
- **Ticks per frame = 24,000 / 30 = 800 ticks/frame**

```python
# Konversi frame → ticks untuk Sprint 3:
def frame_to_ticks(frame_number: int, fps: float = 30.0) -> int:
    TICKS_PER_SECOND = 24000
    return int((frame_number / fps) * TICKS_PER_SECOND)

# Contoh:
# frame 0  → 0x00000000 = 0 ticks
# frame 30 → 0x00005DC0 = 24000 ticks  (1 detik)
# frame 90 → 0x00011940 = 72000 ticks  (3 detik) ← sesuai KF1 di sample!
# frame 120 → 0x00017700 = 96000 ticks (4 detik) ← sesuai KF2 di sample!
```

### 6.4 Opacity Keyframe Example dari Sample

Opacity layer "HI 2" (text layer), fade in dari frame 90→120:

```
lhd3: "00d00bee000000000000000200000001000000300000000400000001000000040000000000000000000000000000000000000000"
ldat: "00011940 0101 0000 00000000 00000000000000000000000000000000000000000000000000000000000000000000000000000000
       00017700 0101 0000 3ff00000 00000000 00000000 00000000 000000000000000000000000000000000000000000000000"

# KF1: time=72000(frame90), interpolation=0101, value=0.0 (opacity 0%)
# KF2: time=96000(frame120), interpolation=0101, value=3ff0(=1.0)(opacity 100%)
```

**IEEE754 nilai yang sering dipakai:**
```python
opacity_0_pct   = "0000000000000000"  # 0.0
opacity_100_pct = "3ff0000000000000"  # 1.0 (dalam AE sistem, *100 = 100%)
scale_100_pct   = "4059000000000000"  # 100.0 (scale dalam %)
```

---

## 7. Solid Layer — `<ldta>` dan `<Pin>` di `<Sfdr>`

Setiap solid layer di comp merujuk ke footage solid yang ada di folder Solids.

### 7.1 Solid Footage di `<Sfdr>`

```xml
<Item>  <!-- di dalam <Sfdr> yang ada di Item "Solids" -->
    <iide bdata="0e000000"/>     <!-- footage item ID (little-endian) -->
    <idta bdata="..."/>
    <string/>
    <Pin>
        <sspc bdata="..."/>      <!-- solid spec -->
        <string/>
        <opti bdata="[SOLID_DATA]"/>  <!-- solid color + name -->
        <pgui bdata="[GUID]"/>   <!-- unique ID untuk solid ini -->
        <CLRS>...</CLRS>         <!-- color space settings -->
        <mnfo>...</mnfo>         <!-- misc info -->
    </Pin>
    <ftgi bdata="..."/>
</Item>
```

### 7.2 Solid Color Encoding di `<opti>`

Format `opti` bdata (hex):
```
536f6c6900          → "Solid\0" magic bytes
09000011a           → type/size header
3f800000            → width (IEEE754 float: 1.0 = normalized)
[R_float_4bytes]    → Red channel (IEEE754 big-endian float 0.0–1.0)
[G_float_4bytes]    → Green channel
[B_float_4bytes]    → Blue channel
[NAME_bytes]        → solid name as UTF-8 bytes
```

Contoh dari sample (Blue Solid):
```python
# R=0.185, G=0.000, B=0.984 → RGB(47, 0, 251) ≈ blue-ish
import struct

def color_hex_to_opti(color_hex: str, name: str) -> str:
    """Convert '#RRGGBB' + name to opti bdata hex string."""
    r = int(color_hex[1:3], 16) / 255.0
    g = int(color_hex[3:5], 16) / 255.0
    b = int(color_hex[5:7], 16) / 255.0
    r_bytes = struct.pack('>f', r).hex()
    g_bytes = struct.pack('>f', g).hex()
    b_bytes = struct.pack('>f', b).hex()
    name_bytes = name.encode('utf-8').hex()
    # ... full opti construction di aepx_generator.py
```

---

## 8. Pola Template Yang Bisa Disalin Verbatim (Sprint 3)

Bagian-bagian ini **selalu sama** untuk tiap komposisi baru dan cukup disalin:

### 8.1 Layer Styles Group (selalu kosong untuk solid sederhana)
```xml
<tdmn bdata="41444245204c61796572205374796c6573..."/>
<tdgp>
    <tdsb bdata="00000003"/>
    <tdsn><string>-_0_/-</string></tdsn>
    <tdmn bdata="4144424520426c656e64204f7074696f6e732047726f7570..."/>
    <tdgp>
        <tdsb bdata="00000003"/>
        <tdsn><string>-_0_/-</string></tdsn>
        <tdmn bdata="414442452041647620426c656e642047726f7570..."/>
        <tdgp>
            <tdsb bdata="00000001"/>
            <tdsn><string>-_0_/-</string></tdsn>
            <tdmn bdata="414442452047726f757020456e64..."/>
        </tdgp>
        <tdmn bdata="414442452047726f757020456e64..."/>
    </tdgp>
    <!-- + dropShadow, innerShadow, outerGlow, etc. (semua disabled) -->
    <tdmn bdata="414442452047726f757020456e64..."/>
</tdgp>
```

### 8.2 Default Camera (`<DLay>`), Scene Views (`<SLay>`), Custom Views (`<CLay>`)
Salin **verbatim** dari file `sample.aepx`. Nilainya tidak berubah antar project.

### 8.3 Solid Footage Template
```
<sspc> berbeda per solid (size, name, ID)
<opti> berisi warna + nama
<pgui> = GUID unik → generate dengan uuid4()
```

---

## 9. Quick Reference: Minimal Solid Layer untuk Sprint 3

Untuk generate 1 solid layer dengan keyframe opacity:

```xml
<Layr>
    <ldta bdata="[LAYER_DATA]"/>
    <string>[LAYER_NAME]</string>
    <tdgp>
        <tdsb bdata="00000001"/>
        <tdsn><string/></tdsn>
        
        <!-- Mask Parade (kosong) -->
        <tdmn bdata="41444245204d61736b20506172616465..."/>
        <tdgp>
            <tdsb bdata="00000001"/>
            <tdsn><string>-_0_/-</string></tdsn>
            <tdmn bdata="41444245204d61736b2041746f6d..."/>
            <!-- mask atom contents -->
            <tdmn bdata="414442452047726f757020456e64..."/>
        </tdgp>
        
        <!-- Transform Group -->
        <tdmn bdata="41444245205472616e73666f726d2047726f7570..."/>
        <tdgp>
            <tdsb bdata="00000001"/>
            <tdsn><string>-_0_/-</string></tdsn>
            
            <!-- Anchor Point -->
            <tdmn bdata="4144424520416e63686f7220506f696e74..."/>
            <tdbs><!-- static value --></tdbs>
            
            <!-- Position (with keyframes) -->
            <tdmn bdata="4144424520506f736974696f6e..."/>
            <tdbs>
                <tdsb bdata="00000001"/>
                <tdsn><string>-_0_/-</string></tdsn>
                <tdb4 bdata="[METADATA]"/>
                <list>
                    <lhd3 bdata="[KF_HEADER]"/>
                    <ldat bdata="[KF_DATA]"/>  <!-- position keyframes -->
                </list>
            </tdbs>
            
            <!-- Scale (with keyframes) -->
            <tdmn bdata="41444245205363616c65..."/>
            <tdbs><!-- scale keyframes --></tdbs>
            
            <!-- Opacity (with keyframes) -->
            <tdmn bdata="41444245204f706163697479..."/>
            <tdbs>
                <list>
                    <lhd3 bdata="[KF_HEADER]"/>
                    <ldat bdata="[KF_DATA]"/>
                </list>
            </tdbs>
            
            <tdmn bdata="414442452047726f757020456e64..."/>  <!-- CLOSE Transform -->
        </tdgp>
        
        <!-- Layer Styles (copy verbatim) -->
        <!-- ... -->
        
        <tdmn bdata="414442452047726f757020456e64..."/>  <!-- CLOSE Layer root group -->
    </tdgp>
    
    <Gide>
        <gdta bdata="0000000000000000"/>
        <list>
            <lhd3 bdata="00d00bee000000000000000000000001000000100000000200000001000000020000000000000000000000000000000000000000"/>
        </list>
    </Gide>
</Layr>
```

---

## 10. File-File Output Sprint 0

| File | Lokasi | Status |
|---|---|---|
| `sample.aepx` | `reference/sample_simple.aepx` | ✅ Ada (dari Nafiza) |
| `aepx_structure_notes.md` | `reference/aepx_structure_notes.md` | ✅ File ini |
| `comp.aepx.j2` | `backend/generator/templates/comp.aepx.j2` | ✅ Lihat file terpisah |

---

## 11. Catatan Penting untuk Sprint 3

1. **Jangan rebuild cdta dari scratch** — salin dari `sample.aepx` dan patch width/height saja
2. **ADBE Group End wajib menutup setiap `<tdgp>`** — tanpa ini AE akan crash saat membuka
3. **Ticks = frame × 800** untuk 30fps (terbukti dari keyframe analysis)
4. **Opacity value di keyframe = 0.0–1.0** (float), bukan 0–100 (AE tampilkan ×100)
5. **GUID solid footage** harus unik per solid — gunakan `uuid.uuid4()`
6. **Layer order**: layer pertama dalam XML = layer paling **atas** di AE timeline
7. **`<tdsn><string>-_0_/-</string></tdsn>`** — gunakan string ini verbatim untuk semua property internal

---

*Sprint 0 complete. Sprint 1 dapat dimulai.*
