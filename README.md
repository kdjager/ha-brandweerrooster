# Brandweerrooster / FireServiceRota voor Home Assistant

## Blueprints

De integratie installeert tijdens het opstarten automatisch vier kant-en-klare automatiseringsblueprints in Home Assistant onder **Instellingen → Automatiseringen & scènes → Blueprints** (`blueprints/automation/brandweerrooster/`):

| Blueprint | Beschrijving | Import |
| --- | --- | --- |
| **Incident Turnout Routine** | Schakelt verlichting in, opent (garage)deuren en speelt Brandweerrooster TTS af bij een melding (met optioneel prioriteit-, voertuig/taak-, tijdvenster- en beschikbaarheidsfilter). | [![Import Blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/kdjager/ha-brandweerrooster/blob/main/custom_components/brandweerrooster/blueprints/automation/incident_turnout_routine.yaml) |
| **Actionable Incident Notification** | Stuurt een pushmelding naar de Home Assistant Companion App met knoppen **Opkomst bevestigen** en **Weigeren** en geeft de reactie direct door aan Brandweerrooster. | [![Import Blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/kdjager/ha-brandweerrooster/blob/main/custom_components/brandweerrooster/blueprints/automation/actionable_incident_notification.yaml) |
| **Auto-Availability via Geofencing** | Zet je beschikbaarheid automatisch op **niet beschikbaar** zodra je verder dan een ingestelde afstand van de kazerne bent, en wist de uitzondering optioneel bij terugkeer. | [![Import Blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/kdjager/ha-brandweerrooster/blob/main/custom_components/brandweerrooster/blueprints/automation/geofence_availability.yaml) |
| **Upcoming Duty Reminder** | Stuurt voorafgaand aan een ingeplande dienst op je Brandweerrooster Diensten-kalender een herinnering of voert eigen acties uit. | [![Import Blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/kdjager/ha-brandweerrooster/blob/main/custom_components/brandweerrooster/blueprints/automation/duty_reminder.yaml) |
