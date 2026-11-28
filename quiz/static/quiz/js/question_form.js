document.addEventListener("DOMContentLoaded", function () {

    const typeField =
        document.getElementById("id_question_type");

    const expectedAnswer =
        document.getElementById("id_expected_answer")
            ?.closest(".mb-3");

    const expectedCode =
        document.getElementById("id_expected_code")
            ?.closest(".mb-3");

    const codeField =
        document.getElementById("id_code")
            ?.closest(".mb-3");

    function updateForm() {

        if (!typeField) return;

        const type = typeField.value;

        if (expectedAnswer)
            expectedAnswer.style.display = "none";

        if (expectedCode)
            expectedCode.style.display = "none";

        if (codeField)
            codeField.style.display = "none";

        switch (type) {

            case "single":

                break;

            case "multiple":

                break;

            case "true_false":

                break;

            case "short_text":

                if (expectedAnswer)
                    expectedAnswer.style.display = "block";

                break;

            case "essay":

                break;

            case "code":

                if (codeField)
                    codeField.style.display = "block";

                if (expectedCode)
                    expectedCode.style.display = "block";

                break;

        }

    }

    updateForm();

    if (typeField)
        typeField.addEventListener(
            "change",
            updateForm
        );

});