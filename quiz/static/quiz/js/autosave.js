document.addEventListener("DOMContentLoaded", function () {

    const form = document.querySelector("form");

    if (!form) return;

    const badge = document.getElementById("savedBadge");

    const csrf = document.querySelector(
        "[name=csrfmiddlewaretoken]"
    ).value;

    const url = document.getElementById(
        "save_answer_url"
    ).value;

    const attempt = document.getElementById(
        "attempt_id"
    ).value;

    const question = document.getElementById(
        "question_id"
    ).value;

    let timeout = null;

    //--------------------------------------------------
    // Save Function
    //--------------------------------------------------

    function saveAnswer() {

        const formData = new FormData();

        formData.append(
            "attempt",
            attempt
        );

        formData.append(
            "question",
            question
        );

        //--------------------------------------------------
        // Single / True False
        //--------------------------------------------------

        const radio = document.querySelector(
            'input[name="selected_option"]:checked'
        );

        if (radio) {

            formData.append(
                "selected_option",
                radio.value
            );

        }

        //--------------------------------------------------
        // Multiple Choice
        //--------------------------------------------------

        document
            .querySelectorAll(
                'input[name="selected_option"]:checked[type="checkbox"]'
            )
            .forEach(function (checkbox) {

                formData.append(
                    "selected_option",
                    checkbox.value
                );

            });

        //--------------------------------------------------
        // Text Answer
        //--------------------------------------------------

        const textAnswer = document.querySelector(
            '[name="text_answer"]'
        );

        if (textAnswer) {

            formData.append(
                "text_answer",
                textAnswer.value
            );

        }

        //--------------------------------------------------
        // Code Answer
        //--------------------------------------------------

        const codeAnswer = document.querySelector(
            '[name="code_answer"]'
        );

        if (codeAnswer) {

            formData.append(
                "code_answer",
                codeAnswer.value
            );

        }

        //--------------------------------------------------
        // Remaining Seconds
        //--------------------------------------------------

        const remain = document.getElementById(
            "remaining_seconds"
        );

        if (remain) {

            formData.append(
                "remaining_seconds",
                remain.value
            );

        }

        //--------------------------------------------------
        // AJAX
        //--------------------------------------------------

        fetch(url, {

            method: "POST",

            headers: {

                "X-CSRFToken": csrf,

            },

            body: formData,

        })

        .then(response => response.json())

        .then(data => {

            if (data.success) {

                if (badge) {

                    badge.style.display = "inline-block";

                    badge.innerHTML = "✔ Saved";

                    setTimeout(function () {

                        badge.style.display = "none";

                    }, 1200);

                }

            }

        })

        .catch(error => {

            console.error(error);

        });

    }

    //--------------------------------------------------
    // Debounce
    //--------------------------------------------------

    function delayedSave() {

        clearTimeout(timeout);

        timeout = setTimeout(

            saveAnswer,

            500

        );

    }

    //--------------------------------------------------
    // Radio
    //--------------------------------------------------

    document.querySelectorAll(

        'input[type="radio"]'

    ).forEach(function (item) {

        item.addEventListener(

            "change",

            delayedSave

        );

    });

    //--------------------------------------------------
    // Checkbox
    //--------------------------------------------------

    document.querySelectorAll(

        'input[type="checkbox"]'

    ).forEach(function (item) {

        item.addEventListener(

            "change",

            delayedSave

        );

    });

    //--------------------------------------------------
    // Textarea
    //--------------------------------------------------

    document.querySelectorAll(

        "textarea"

    ).forEach(function (item) {

        item.addEventListener(

            "keyup",

            delayedSave

        );

    });

});