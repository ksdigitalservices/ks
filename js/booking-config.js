/*
 * Daily booking schedule configuration.
 * Timezone is fixed to India Standard Time.
 */
const OPEN_HOUR = 8;
const OPEN_MINUTE = 0;
const OPEN_SECOND = 15;
const TIME_ZONE = "Asia/Kolkata";

/* Current wall-clock components in Asia/Kolkata. */
function getIndiaDateParts() {
    const formatter = new Intl.DateTimeFormat("en-US", {
        timeZone: TIME_ZONE,
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hourCycle: "h23"
    });

    const result = {};
    for (const part of formatter.formatToParts(new Date())) {
        if (part.type !== "literal") result[part.type] = Number(part.value);
    }
    return result;
}

/*
 * Convert India wall-clock time into a UTC-based representation.
 * Both "now" and the target use this same representation, so
 * the visitor's device timezone does not affect the countdown.
 */
function getIndiaNowAsUTC() {
    const p = getIndiaDateParts();
    return new Date(Date.UTC(
        p.year, p.month - 1, p.day,
        p.hour, p.minute, p.second
    ));
}

function getOpeningDateForToday() {
    const p = getIndiaDateParts();
    return new Date(Date.UTC(
        p.year, p.month - 1, p.day,
        OPEN_HOUR, OPEN_MINUTE, OPEN_SECOND
    ));
}

/* Return the opening target for today, or tomorrow if today's time passed. */
function getNextOpeningDate() {
    const now = getIndiaNowAsUTC();
    const todayOpening = getOpeningDateForToday();

    if (now.getTime() < todayOpening.getTime()) {
        return todayOpening;
    }

    const tomorrow = new Date(todayOpening);
    tomorrow.setUTCDate(tomorrow.getUTCDate() + 1);
    return tomorrow;
}

/* True from 08:00:15 IST until midnight each day. */
function isBookingOpen() {
    return getIndiaNowAsUTC().getTime() >= getOpeningDateForToday().getTime();
}

function getOpeningTimeText() {
    const configuredTime = new Date(Date.UTC(
        2000, 0, 1, OPEN_HOUR, OPEN_MINUTE, OPEN_SECOND
    ));

    return new Intl.DateTimeFormat("en-US", {
        timeZone: TIME_ZONE,
        hour: "numeric",
        minute: "2-digit",
        second: "2-digit",
        hour12: true
    }).format(configuredTime);
}
