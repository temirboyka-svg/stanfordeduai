document.addEventListener("DOMContentLoaded", function () {

    const timer = document.getElementById("timer");
    const hidden = document.getElementById("remaining_seconds");

    if (!timer || !hidden) return;

    let seconds = parseInt(hidden.value);

    function formatTime(sec) {

        const minutes = Math.floor(sec / 60);
        const remain = sec % 60;

        return (
            String(minutes).padStart(2, "0") +
            ":" +
            String(remain).padStart(2, "0")
        );

    }

    function updateTimer() {

        timer.innerText = formatTime(seconds);

        hidden.value = seconds;

        // Normal
        timer.classList.remove(
            "bg-warning",
            "bg-danger"
        );

        timer.classList.remove(
            "blink"
        );

        // 60 soniyadan kam
        if (seconds <= 60) {

            timer.classList.add("bg-warning");

        }

        // 30 soniyadan kam
        if (seconds <= 30) {

            timer.classList.remove("bg-warning");

            timer.classList.add("bg-danger");

            timer.classList.add("blink");

        }

    }

    updateTimer();

    const interval = setInterval(function () {

        seconds--;

        updateTimer();

        if (seconds <= 0) {

            clearInterval(interval);

            const finishBtn = document.querySelector(
                'button[value="finish"]'
            );

            if (finishBtn) {

                finishBtn.click();

            }

        }

    }, 1000);

});