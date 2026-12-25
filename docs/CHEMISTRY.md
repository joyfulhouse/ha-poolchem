# Pool Chemistry Reference

This document explains the water chemistry concepts and calculations used by the Pool Chemistry integration.

## Water Balance Indices

### Calcium Saturation Index (CSI)

The CSI is the **primary water balance index** used by this integration. It's based on the methodology from Trouble Free Pool (TFP) and accounts for cyanuric acid's buffering effect on alkalinity.

**Formula:**
```
CSI = pH - 11.677 + log10(CH) + log10(CarbAlk) - Ionic - 1412.5 / (T°C + 273.15) + 4.7375
```

Where:
- **CH**: Calcium hardness
- **CarbAlk**: Total alkalinity less the part contributed by CYA and borates
- **Ionic**: Ionic strength correction from calcium, alkalinity and salt
- **T°C**: Water temperature in Celsius

**Interpretation:**

| CSI Value | Condition | Effect |
|-----------|-----------|--------|
| < -0.6 | Severely Corrosive | Rapid etching of plaster, metal corrosion |
| -0.6 to -0.3 | Slightly Corrosive | Gradual surface damage |
| -0.3 to +0.3 | **Balanced** | Ideal range for pool water |
| +0.3 to +0.6 | Slightly Scaling | Calcium deposits may form |
| > +0.6 | Severely Scaling | Rapid scale formation |

### Langelier Saturation Index (LSI)

The LSI is the **traditional water balance index**. It's provided for reference. It corrects alkalinity for CYA, but not for borates.

**Formula:**
```
LSI = pH + TF + CF + AF - TDSF
```

Where TF is the temperature factor, CF is log10(calcium hardness) - 0.4, and AF is log10 of the CYA-corrected alkalinity.

TDSF is the factor for total dissolved solids: 12.1 up to 500 ppm, and 12.1 + 0.333 × log10(TDS / 500) above. That is 12.2 at 1000 ppm and 12.37 at 3200 ppm. It uses the TDS or the salt reading, whichever is higher. Without a TDS sensor, TDS counts as 1000 ppm. When a TDS sensor is set up but has no [plausible reading](#plausible-readings), LSI is unavailable.

## FC/CYA Relationship

Free chlorine (FC) effectiveness depends heavily on cyanuric acid (CYA) levels. The FC/CYA ratio indicates chlorine adequacy.

**Calculation:**
```
FC/CYA Ratio = (FC / CYA) × 100%
```

**Recommended Minimums:**

| Pool Type | Minimum FC/CYA Ratio |
|-----------|---------------------|
| Traditional Chlorine | 7.5% |
| Saltwater (SWG) | 5.0% |

**Example:**
- CYA = 40 ppm
- Minimum FC for traditional pool = 40 × 0.075 = 3.0 ppm
- Minimum FC for saltwater pool = 40 × 0.05 = 2.0 ppm

## Target Chemistry Values

### Default Targets

| Parameter | Default Target | Typical Range |
|-----------|---------------|---------------|
| pH | 7.5 | 7.2 - 7.8 |
| Free Chlorine | 5.0 ppm | 3 - 7 ppm |
| Total Alkalinity | 80 ppm | 60 - 120 ppm |
| Calcium Hardness | 350 ppm | 200 - 400 ppm |
| Cyanuric Acid | 40 ppm | 30 - 50 ppm |
| Salt (SWG) | 3200 ppm | 2700 - 3400 ppm |

### Surface Type Considerations

Different pool surfaces have different calcium hardness preferences:

| Surface | Recommended CH |
|---------|---------------|
| Plaster | 250 - 400 ppm |
| Pebble/Aggregate | 200 - 400 ppm |
| Vinyl | 150 - 250 ppm |
| Fiberglass | 200 - 400 ppm |

## Dosing Calculations

### pH Adjustment (Acid Dosing)

Lowering pH requires acid. The amount depends on:
- Current pH and target pH
- Pool volume
- Total alkalinity (higher TA = more acid needed)
- Borates (if present, affect buffering)

The formula comes from PoolMath, which says it is only approximately correct at pH 7.2-7.8,
TA 80-120 and borates near zero. Add acid in steps and retest. There is no acid dose without a
plausible reading for pH, TA and, if mapped, borates.

Check the `notes` attribute of the dose sensors before dosing. For example, below 50 ppm TA it warns
that acid can overshoot: raise TA first, or add the acid in small steps.

The acid dose is 0 when pH is at or below target. The integration does not recommend a
chemical to raise pH.

**Supported Acids:**
| Acid Type | Concentration |
|-----------|--------------|
| Muriatic Acid | 14.5%, 28.3%, 31.45%, 34.6% |
| Dry Acid (Sodium Bisulfate) | ~93% |

### Chlorine Dosing

Raising FC requires chlorine. The amount depends on:
- Current FC and target FC
- Pool volume
- Chlorine source strength

**Supported Chlorine Sources:**
Liquid chlorine is dosed in fluid ounces. The solid products are dosed in ounces by weight.

| Source | Available Chlorine |
|--------|-------------------|
| Liquid Bleach | 6%, 8.25%, 10%, 12.5% |
| Cal-Hypo | 65%, 73% |
| Dichlor | ~56% |
| Trichlor | ~90% |

**Note:** Dichlor and Trichlor also add CYA, and Cal-Hypo also adds calcium. The dose does not account for this.

### Alkalinity Adjustment

Raising TA uses baking soda (sodium bicarbonate).

**Formula:**
```
Ounces = (Target TA - Current TA) × Pool Gallons × 0.000235
```

### Calcium Hardness Adjustment

Raising CH uses calcium chloride dihydrate (77-80% flake). Anhydrous calcium chloride (94-97%)
is stronger: use about 25% less.

**Formula:**
```
Ounces = (Target CH - Current CH) × Pool Gallons × 0.000196
```

### Cyanuric Acid Adjustment

Raising CYA uses stabilizer (cyanuric acid). The dose needs a CYA reading: without one the
sensor is unavailable, because assuming 0 ppm would recommend a full dose. Salt and borates
work the same way.

**Formula:**
```
Ounces = (Target CYA - Current CYA) × Pool Gallons × 0.00013
```

### Salt Adjustment (Saltwater Pools)

Raising salt uses pool salt.

**Formula:**
```
Pounds = (Target Salt - Current Salt) × Pool Gallons × 0.00000837
```

## Plausible Readings

A reading outside these limits counts as no reading. The doses that need it are unavailable. So are
CSI and LSI, except that they don't use free chlorine, and only LSI uses TDS. The limits are wide on
purpose: they catch sensor faults, they are not targets.

| Reading | Used from | to | Based on |
|---------|-----------|----|----------|
| Temperature | 33 °F | 120 °F | Above freezing. Spas run up to 104 °F |
| pH | 6 | 9 | The range [PoolMath](https://www.troublefreepool.com/calc.html) accepts |
| Free chlorine | 0 ppm | 80 ppm | Twice the highest shock level in the [TFP chart](https://www.troublefreepool.com/blog/2019/01/18/free-chlorine-and-cyanuric-acid-relationship-explained/) (39 ppm) |
| Total alkalinity | 1 ppm | 500 ppm | Twice the [SpinTouch](https://lamotte.com/product/mobile-waterlink-spin-touch-3581/) test range (250 ppm) |
| Calcium hardness | 1 ppm | 1600 ppm | Twice the SpinTouch test range (800 ppm) |
| Cyanuric acid | 0 ppm | 300 ppm | Twice the SpinTouch test range (150 ppm) |
| Salt, TDS | 1 ppm | 40000 ppm | Just above seawater (about 35000 ppm) |
| Borates | 0 ppm | 120 ppm | 1.5 times the SpinTouch test range (80 ppm) |

Some faults can't be detected:

- A free chlorine, cyanuric acid or borates reading of 0 can be real, so it is used.
- A wrong reading within these limits is used, unless it [contradicts the others](#contradicting-readings).
- Old readings are used unless you set up the [water test age](CONFIGURATION.md#water-test-age). Test
  the water again before dosing.

## Contradicting Readings

Stabilizer and borates are part of total alkalinity. How much they add depends on pH. If they add up to
all of the measured alkalinity or more, at least one of these readings is wrong. CSI can't be calculated
then, and these doses are unavailable:

| Dose | Uses | Unavailable |
|------|------|-------------|
| Acid | pH, total alkalinity, borates | Always |
| Baking soda | Total alkalinity | Always |
| Stabilizer | Cyanuric acid | When the cyanuric acid reading is above 0 |
| Borates | Borates | When the borates reading is above 0 |

The chlorine, calcium and salt doses don't use these readings, so they stay available. The
`check_readings` attribute of **Reading Status** lists the readings to test again. If the new results are the
same, have the water tested with another kit or at a pool store before you add a chemical whose dose is
unavailable.

**Most wrong readings are not noticed this way.** Only readings that can't fit together at all are. For
example, a borates sensor reads 100 ppm in a pool without borates, at pH 8.2. At a total alkalinity of 50 ppm
there is no acid dose. At 80 ppm the readings could be right, so the acid dose is shown, although it is 8 times
too high. Before a large dose, test again to confirm the readings. Then add it in parts and test in between.

## Temperature Effects

Temperature affects:
- **CSI/LSI calculations**: Higher temperatures increase saturation
- **Chlorine effectiveness**: Higher temps reduce chlorine stability

The integration auto-detects temperature units (°C or °F) from the source sensor's `unit_of_measurement` attribute and converts as needed.

## Borates

Borates (typically from boric acid or borax) provide:
- pH buffering (reduces pH drift)
- Algae inhibition
- Softer feel

The borates dose is for borax, which raises pH strongly. The `notes` attribute gives the muriatic
acid needed to offset it.

When borates are present, they affect pH adjustment calculations. The integration accounts for this if a borates sensor is configured.

## References

- [Trouble Free Pool](https://www.troublefreepool.com/) - TFP methodology
- [Pool Math App](https://www.troublefreepool.com/blog/pool-math/) - Calculation reference
- APSP/ANSI Standards - Industry guidelines
