# Configuration

Full configuration reference for Pool Chem.

## Adding the Integration

After installation (see [INSTALL.md](../INSTALL.md)), add the integration through the Home Assistant UI:

1. Go to **Settings → Devices & Services**.
2. Click **+ Add Integration**.
3. Search for **Pool Chem** and select it.
4. Complete the configuration flow described below. It then asks for the
   [configuration options](#configuration-options), which you can change later.

## Configuration Flow

### Step 1 — Pool Configuration

| Field | Description | Example |
|---|---|---|
| Pool Name | Friendly name for your pool | `Backyard Pool` |
| Pool Volume | Volume in gallons | `15000` |
| Pool Type | Chlorine, Saltwater (SWG), or Mineral | `Saltwater` |
| Surface Type | Plaster, Pebble, Vinyl, Fiberglass, or Painted | `Pebble` |

### Step 2 — Required Sensors

Map existing sensor entities for:

| Sensor | Description | Example Entity |
|---|---|---|
| Temperature | Water temperature (°F or °C auto-detected) | `sensor.pool_temperature` |
| pH | Current pH level | `sensor.pool_ph` |
| Free Chlorine | FC in ppm | `sensor.pool_free_chlorine` |
| Total Alkalinity | TA in ppm | `sensor.pool_alkalinity` |
| Calcium Hardness | CH in ppm | `sensor.pool_calcium` |

You can also pick `input_number` helpers. Set the unit of a temperature helper to °C or °F: without
a unit it is read as °F.

### Step 3 — Optional Sensors

Optionally map sensors for:

| Sensor | Description | When to Use |
|---|---|---|
| Cyanuric Acid | CYA/Stabilizer in ppm | Outdoor pools with stabilizer |
| Salt | Salt level in ppm | Saltwater pools |
| TDS | Total dissolved solids | If available |
| Borates | Borate level in ppm | If using borates |

## Configuration Options

Access post-setup options via **Settings → Devices & Services → Pool Chem → Configure**.

### Target Chemistry Values

| Parameter | Default | Description |
|---|---|---|
| Target pH | 7.5 | Desired pH level |
| Target FC | 5.0 ppm | Desired free chlorine |
| Target TA | 80 ppm | Desired total alkalinity |
| Target CH | 350 ppm | Desired calcium hardness |
| Target CYA | 40 ppm | Desired cyanuric acid |
| Target Salt | 3200 ppm | Desired salt (SWG pools only) |

### Chemical Types

**Acid type** (for pH lowering):
- Muriatic Acid 14.5%, 28.3%, 31.45%, 34.6%
- Dry Acid (Sodium Bisulfate)

**Chlorine source**:
- Liquid Bleach 6%, 8.25%, 10%, 12.5%
- Cal-Hypo 65%, 73%
- Dichlor
- Trichlor

### Dosing Sensor Toggles

Individual dosing sensors can be enabled or disabled to match the chemicals you actually use.

### Water Test Age

Old test results give wrong doses, and after dosing they recommend the same dose again. Pool Chem
stops using them when it knows when the water was tested.

| Option | Default | Description |
|---|---|---|
| Time of the last water test | Not set | A timestamp sensor, or an `input_datetime` helper with date and time |
| Oldest test to use | 3 days | 1 to 60 days |
| Live readings | None | Readings from a permanent sensor, such as a pH probe. All others count as test results |

- **LaMotte SpinTouch:** choose **Report Time**, which is when the water was tested. **Last Reading** is
  when Home Assistant received the result.
- **Other tests:** create a **Date and/or time** helper with both date and time, and set it after each test.
- **All readings are live:** select all of them under Live readings.

When the test is too old, or its time is missing or in the future, its readings are not used. Every
dose and index that needs one of them is unavailable. `sensor.{pool}_reading_status` says why, and
its `unused_readings` attribute lists the readings.

The 3 days are our choice. Free chlorine and pH change fastest: the CDC tells owners to
[test both at least twice a day](https://www.cdc.gov/healthy-swimming/about/home-pool-and-hot-tub-water-treatment-and-testing.html).
You can allow more days, but then test free chlorine and pH again before dosing. Always test again
after dosing too: Pool Chem doesn't know what you added.

**Without a test time, readings of any age are used.** This is how pools that were set up before this
option keep working. Home Assistant shows a notice under **Settings → System → Repairs** until you
choose a test time, mark all readings as live, or ignore the notice.

## Reconfiguration

Use **Reconfigure** from the entry menu for pool details and sensor mappings. Adjust
targets with the pool’s number entities. Use **Configure** for chemical types and
dosing sensor toggles.

## Advanced Options

Each pool is configured as a separate integration instance. Users with multiple bodies of water
(pool + spa) add the integration multiple times, each with its own configuration and entity set.
