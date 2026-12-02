document.addEventListener("DOMContentLoaded", function () {

    const timer = document.getElementById("timer");
    const hidden = document.getElementById("remaining_seconds");
    const form = document.querySelector("form");
    const leaveFinishAction = document.getElementById(
        "leave_finish_action"
    );

    if (!form || !leaveFinishAction || !timer || !hidden) return;

    let finishRequested = false;
    let formSubmitting = false;

    form.addEventListener("submit", function () {
        formSubmitting = true;
    });

    function finishQuiz() {
        if (finishRequested || formSubmitting) return;

        finishRequested = true;
        leaveFinishAction.disabled = false;
        leaveFinishAction.value = "finish";

        if (typeof form.requestSubmit === "function") {
            form.requestSubmit();
        } else {
            form.submit();
        }
    }

    let seconds = Math.max(0, parseInt(hidden.value, 10) || 0);
    const deadline = Date.now() + seconds * 1000;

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

        seconds = Math.max(
            0,
            Math.ceil((deadline - Date.now()) / 1000)
        );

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
        if (seconds <= 60 && seconds > 30) {

            timer.classList.add("bg-warning");

        }

        // 30 soniyadan kam
        if (seconds <= 30 && seconds > 0) {

            timer.classList.remove("bg-warning");

            timer.classList.add("bg-danger");

            timer.classList.add("blink");

        }

    }

    updateTimer();

    const interval = setInterval(function () {
        updateTimer();

        if (seconds === 0) {
            clearInterval(interval);
            finishQuiz();
        }

    }, 1000);

});