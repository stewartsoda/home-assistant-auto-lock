# Auto Lock for Home Assistant

Custom integration that re-locks a lock left unlocked. Copy `custom_components/auto_lock`
into your HA config's `custom_components/`, restart, then **Settings → Devices & services →
Add integration → Auto lock**. Add it once per lock; each instance has its own settings
(editable via **Configure**).

| Option | Meaning |
|---|---|
| Lock / Door sensor | Pick any `lock` entity and (optionally) a `binary_sensor` (on = open) |
| Lock after being unlocked for | Seconds the lock may stay unlocked |
| Never lock while door is open | Avoids the deadbolt extending into an open door; waits until it closes |
| Wait after door closes | Grace period after closing so you aren't locked mid-entry |
| Active from / until, days | Time window (overnight OK; equal times = all day). Delay counts from window start if already unlocked |
| Retries / interval | Re-attempt if the lock jams or doesn't report locked |

Each instance gets a switch to pause it (attribute `next_lock_at` shows the pending time).
Events: `auto_lock_locked` and `auto_lock_failed` (data: `entity_id`, `attempts`) — use the
latter to trigger a notification.
