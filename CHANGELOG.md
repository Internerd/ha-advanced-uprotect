# Changelog

All notable changes to this project are documented here. This project uses
[semantic versioning](https://semver.org/); the version in
`custom_components/unifiprotect_zones/manifest.json` is what HACS and Home
Assistant read.

## 0.5.0

### Added

- Reconfigure flow: the host, port, login and SSL setting of an existing entry
  can be changed from its menu (*Reconfigure*), e.g. after the NVR got a new
  IP address. The password field may be left empty to keep the stored one,
  and the flow refuses an address that belongs to a different NVR.
- Reauthentication: when the NVR rejects the stored login, Home Assistant now
  asks for new credentials instead of retrying the old ones forever.

### Changed

- Requires Home Assistant 2025.8 or newer.

### Fixed

- A failed attempt in the setup form no longer clears everything typed in.
- The websocket to the NVR was left open when setting up the entities failed.
- A smart-detect track with an unexpected (non-text) license plate value no
  longer aborts processing of that event.

## 0.4.5

### Fixed

- The integration failed to load at all with the uiprotect release that ships
  with Home Assistant 2026.11 (`cannot import name 'SmartMotionZone'`).
  uiprotect no longer models a camera's Smart Detection Zones or an event's
  smart-detect track, so both are now read from the raw Protect API. Zones
  are re-read on every finished smart-detect event, which is also how zones
  newly drawn in the Protect app get their entities.

## 0.4.4

### Fixed

- No zone activity was reported at all with the uiprotect release that ships
  with current Home Assistant: it removed `get_event_smart_detect_track`, so
  processing every event failed with an `AttributeError`. The track is now
  fetched with `get_event_smart_detect_track_raw` and parsed by the
  integration, with the old call still used where it exists.

## 0.4.3

### Fixed

- Smart detections in a zone with loitering detection turned on were ignored.
  Protect reports those as `smartDetectLoiterZone` events instead of
  `smartDetectZone`, so none of that camera's zone entities ever switched on.

## 0.4.2

### Fixed

- Unloading or reloading the integration closed its Home Assistant aiohttp
  session, which Home Assistant reports as "closes the Home Assistant aiohttp
  session". The session is now left to Home Assistant, which detaches it when
  the entry is unloaded. The config flow's connection check did the same and
  now detaches its throwaway session instead.
- Every update Protect sends for an event that has already ended (thumbnail,
  heatmap, metadata) was processed as a new detection: the per-zone binary
  sensors pulsed again and the event entity fired the same event several
  times. Each event is now reported once, plus once more only if Protect
  attaches a new license plate to it afterwards.

## 0.4.0

### Added

- `binary_sensor.<camera>_<zone>_activity` for every Smart Detection Zone:
  turns on when *any* object was tracked inside that zone, whatever Protect
  classified it as. It is the closest the Protect API gets to "motion in this
  zone", and it also covers object types that have no entity of their own
  (`package`, `face`). Its `object_types` attribute lists what was seen.
- The event entity and `sensor.<camera>_detected_object_type` gained
  `object_types_by_zone` (zone name → object types tracked in that zone).

### Fixed

- A camera that had no Smart Detection Zone when the integration started
  only ever got its per-zone binary sensors when the first zone was drawn -
  the event entity and the two per-camera sensors were created once at
  startup and never afterwards, so that camera stayed without them until the
  integration was reloaded. All three platforms now re-check a camera when
  its zones change.

### Notes

- Protect's pixel-based **Motion Detection** zones remain out of reach: a
  plain `motion` event carries no zone reference anywhere in the local API
  (no field on the event, nothing in its metadata, only a global
  `isMotionDetected` on the camera). See "Known limitations" in the README.

## 0.3.0

### Added

- `sensor.<camera>_<zone>_license_plate_number` for every zone that detects
  vehicles: the **state is the recognized plate text**, so the current plate
  per zone is visible on a dashboard and usable in templates without digging
  through attributes. It keeps its last value (also across restarts) instead
  of pulsing, and carries `zone`, `license_plates`, `license_plate_source`,
  `event_id` and `last_detected` as attributes.
- Plates are now also read from the event's own detection metadata, not just
  from the smart-detect track points, so a plate Protect reports only at
  event level is no longer lost.
- When an event contains exactly one plate, that plate is attributed to every
  zone that saw a vehicle (`license_plate_source: event`) - Protect regularly
  reads the plate on a frame that carries no zone ids. Events with more than
  one plate are left unguessed.
- The event entity reports `license_plate` and `license_plates_by_zone`
  (zone name → plates); `sensor.<camera>_detected_object_type` gained the
  same two attributes.
- The per-zone license plate binary sensors gained `license_plate` (the most
  recent one) and `license_plate_source`.

## 0.2.0

### Added

- `sensor.<camera>_detected_object_type` and `sensor.<camera>_lines_crossed`
  per camera, so the object type and the crossed lines of the last zone
  activity are usable without unpacking an event. Both restore their value
  across a restart.
- Up to four binary sensors per camera *and zone* - person, vehicle, animal
  and license plate - that only turn on when that object type was really
  inside that zone. Only the object types a zone is configured for get an
  entity (plus license plate for zones that detect vehicles).
- Zones added in the Protect app show up as entities without a reload.
- An options flow to configure how long the per-zone binary sensors stay on
  (default 10 seconds).
- The event entity now also reports `zones`, `object_types` and
  `license_plates`.
- Entity names are translated (English, German).
- GitHub workflow running hassfest, HACS validation and ruff.

### Fixed

- Crossed lines were resolved against the *zone* name table, so a line could
  be reported under an unrelated zone's name. Protect does not expose line
  names at all, so lines are now reported as `line-<id>`.

### Changed

- Minimum Home Assistant version is 2025.1.0.
- The integration stores its runtime state on the config entry
  (`entry.runtime_data`) instead of `hass.data`.

## 0.1.0

- Initial release: one `event.<camera>_zone_activity` entity per camera with
  the ordered zone path of each finished smart-detect event.
