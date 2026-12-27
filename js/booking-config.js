/*
 * Daily booking schedule configuration.
 * The schedule follows each visitor's local device clock and timezone.
 */ 
const OPEN_HOUR = 20;
const OPEN_MINUTE = 0;
const OPEN_SECOND = 15;

/* Current local system time. */
function getLocalNow() {
    return new Date();
}

/* Today's opening time in the visitor's local timezone. */
function getOpeningDateForToday() {
    const now = getLocalNow();
    return new Date(
        now.getFullYear(),
        now.getMonth(),
        now.getDate(),
        OPEN_HOUR,
        OPEN_MINUTE,
        OPEN_SECOND,
        0
    );
}

/* Return today's opening target, or tomorrow if today's time passed. */
function getNextOpeningDate() {
    const now = getLocalNow();
    const todayOpening = getOpeningDateForToday();

    if (now.getTime() < todayOpening.getTime()) {
        return todayOpening;
    }

    const tomorrow = new Date(todayOpening);
    tomorrow.setDate(tomorrow.getDate() + 1);
    return tomorrow;
}

/* Booking opens at 20:00:15 according to the local system clock. */
function isBookingOpen() {
    return getLocalNow().getTime() >= getOpeningDateForToday().getTime();
}

/* Display the configured opening time in the local system's format. */
function getOpeningTimeText() {
    const configuredTime = new Date(2000, 0, 1, OPEN_HOUR, OPEN_MINUTE, OPEN_SECOND);
    return configuredTime.toLocaleTimeString(undefined, {
        hour: "numeric",
        minute: "2-digit",
        second: "2-digit",
        hour12: true
    });
}
