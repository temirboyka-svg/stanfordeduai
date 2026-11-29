document.addEventListener("DOMContentLoaded", () => {

    // =====================================================
    // ELEMENTS
    // =====================================================

    const typeSelect = document.getElementById("id_question_type");

    const container = document.getElementById("option-container");

    const addButton = document.getElementById("add-option-btn");

    if (!typeSelect || !container || !addButton) {
        return;
    }

    // =====================================================
    // STATE
    // =====================================================

    let optionIndex = 0;

    let existingOptions = [];

    // =====================================================
    // LOAD EXISTING OPTIONS (EDIT MODE)
    // =====================================================

    const jsonScript = document.getElementById(
        "existing-options"
    );

    if (jsonScript) {

        try {

            existingOptions = JSON.parse(
                jsonScript.textContent
            );

        }

        catch (e) {

            console.error(
                "Existing option parse error",
                e
            );

            existingOptions = [];

        }

    }

    // =====================================================
    // HELPERS
    // =====================================================

    function getLetter(index) {

        return String.fromCharCode(
            64 + index
        );

    }

    function clearOptions() {

        container.innerHTML = "";

        optionIndex = 0;

    }

        // =====================================================
    // CREATE OPTION CARD
    // =====================================================

    function createOption(data = {}) {

        optionIndex++;

        const letter = getLetter(optionIndex);

        const text = data.text || "";

        const correct = data.correct || false;

        const image = data.image || "";

        const optionId = data.id || "";

        const card = document.createElement("div");

        card.className = "card shadow-sm mb-3 option-card";

        card.dataset.index = optionIndex;

        card.innerHTML = `

<div class="card-body">

    <div class="d-flex justify-content-between align-items-center mb-3">

        <h5 class="mb-0 text-primary">

            ${letter}

        </h5>

        <button
            type="button"
            class="btn btn-sm btn-outline-danger remove-option">

            <i class="fa-solid fa-trash"></i>

        </button>

    </div>

    <input
        type="hidden"
        name="option_id_${optionIndex}"
        value="${optionId}"
    >

    <div class="mb-3">

        <label class="form-label">

            Option Text

        </label>

        <input

            type="text"

            class="form-control"

            name="option_${optionIndex}"

            value="${text}"

            placeholder="Option ${letter}"

        >

    </div>

    <div class="mb-3">

        <label class="form-label">

            Option Image

        </label>

        <input

            type="file"

            class="form-control"

            name="option_image_${optionIndex}"

        >

    </div>

    ${
        image
        ? `
        <div class="mb-3">

            <img
                src="${image}"
                class="img-fluid rounded border"
                style="max-height:120px;">

        </div>
        `
        : ""
    }

    <div class="form-check form-switch">

        <input

            class="form-check-input"

            type="checkbox"

            name="correct_${optionIndex}"

            ${correct ? "checked" : ""}

        >

        <label class="form-check-label">

            Correct Answer

        </label>

    </div>

</div>

`;

        container.appendChild(card);

    }


        // =====================================================
    // RENDER BUILDER
    // =====================================================

    function renderBuilder() {

        clearOptions();

        const questionType = typeSelect.value;

        // --------------------------------------------
        // Question types without options
        // --------------------------------------------

        if (

            questionType === "essay" ||

            questionType === "short_text" ||

            questionType === "code"

        ) {

            addButton.style.display = "none";

            return;

        }

        addButton.style.display = "inline-block";

        // --------------------------------------------
        // EDIT MODE
        // --------------------------------------------

        if (existingOptions.length > 0) {

            existingOptions.forEach(option => {

                createOption({

                    id: option.id,

                    text: option.text,

                    correct: option.correct,

                    image: option.image,

                });

            });

            return;

        }

        // --------------------------------------------
        // CREATE MODE
        // --------------------------------------------

        if (questionType === "true_false") {

            createOption({

                text: "True"

            });

            createOption({

                text: "False"

            });

            return;

        }

        createOption();

        createOption();

        createOption();

        createOption();

    }


        // =====================================================
    // ADD OPTION
    // =====================================================

    function addNewOption() {

        createOption({

            id: "",

            text: "",

            correct: false,

            image: ""

        });

    }

    // =====================================================
    // REMOVE OPTION
    // =====================================================

    container.addEventListener(

        "click",

        function (e) {

            const btn = e.target.closest(".remove-option");

            if (!btn) return;

            const cards = container.querySelectorAll(".option-card");

            if (cards.length <= 2) {

                alert(
                    "Kamida 2 ta variant bo'lishi kerak."
                );

                return;

            }

            btn.closest(".option-card").remove();

            refreshLetters();

        }

    );

    // =====================================================
    // REFRESH LETTERS
    // =====================================================

    function refreshLetters() {

        const cards = container.querySelectorAll(
            ".option-card"
        );

        optionIndex = 0;

        cards.forEach(card => {

            optionIndex++;

            card.dataset.index = optionIndex;

            const letter = getLetter(optionIndex);

            card.querySelector("h5").innerHTML = letter;

            const textInput = card.querySelector(
                'input[type="text"]'
            );

            textInput.placeholder =
                "Option " + letter;

        });

    }

    // =====================================================
    // IMAGE PREVIEW
    // =====================================================

    container.addEventListener(

        "change",

        function (e) {

            if (

                !e.target.name.startsWith(
                    "option_image_"
                )

            ) {

                return;

            }

            const file = e.target.files[0];

            if (!file) return;

            const reader = new FileReader();

            reader.onload = function (event) {

                let preview = e.target.parentElement.querySelector(
                    ".option-preview"
                );

                if (!preview) {

                    preview = document.createElement(
                        "img"
                    );

                    preview.className =
                        "img-fluid rounded border mt-2 option-preview";

                    preview.style.maxHeight = "120px";

                    e.target.parentElement.appendChild(
                        preview
                    );

                }

                preview.src = event.target.result;

            };

            reader.readAsDataURL(file);

        }

    );

    // =====================================================
    // ADD BUTTON
    // =====================================================

    addButton.addEventListener(

        "click",

        function () {

            addNewOption();

        }

    );

    // =====================================================
    // TYPE CHANGE
    // =====================================================

    typeSelect.addEventListener(

        "change",

        function () {

            existingOptions = [];

            renderBuilder();

        }

    );

        // =====================================================
    // SINGLE CHOICE VALIDATION
    // =====================================================

    container.addEventListener("change", function (e) {

        if (
            !e.target.classList.contains("form-check-input")
        ) {
            return;
        }

        const type = typeSelect.value;

        // Multiple Choice da bir nechta Correct mumkin
        if (type === "multiple") {
            return;
        }

        // Single va True/False da faqat bittasi Correct
        if (
            type === "single" ||
            type === "true_false"
        ) {

            container
                .querySelectorAll(".form-check-input")
                .forEach(cb => {

                    if (cb !== e.target) {
                        cb.checked = false;
                    }

                });

        }

    });

    // =====================================================
    // FORM VALIDATION
    // =====================================================

    const form = document.querySelector("form");

    form.addEventListener("submit", function (e) {

        const type = typeSelect.value;

        // -------------------------------------
        // Essay / Code / Short Text
        // -------------------------------------

        if (
            type === "essay" ||
            type === "code" ||
            type === "short_text"
        ) {
            return;
        }

        const optionInputs =
            container.querySelectorAll(
                'input[type="text"]'
            );

        // -------------------------------------
        // Empty Option
        // -------------------------------------

        for (const input of optionInputs) {

            if (input.value.trim() === "") {

                alert(
                    "Barcha variantlarni to'ldiring."
                );

                input.focus();

                e.preventDefault();

                return;

            }

        }

        // -------------------------------------
        // Correct Answer
        // -------------------------------------

        const checked =
            container.querySelectorAll(
                ".form-check-input:checked"
            );

        if (checked.length === 0) {

            alert(
                "Kamida bitta to'g'ri javobni belgilang."
            );

            e.preventDefault();

            return;

        }

        // -------------------------------------
        // Single Choice
        // -------------------------------------

        if (
            type === "single" ||
            type === "true_false"
        ) {

            if (checked.length > 1) {

                alert(
                    "Single Choice uchun faqat bitta to'g'ri javob bo'lishi mumkin."
                );

                e.preventDefault();

                return;

            }

        }

    });


        // =====================================================
    // OPTION ORDER
    // =====================================================

    function updateOrderFields() {

        const cards = container.querySelectorAll(".option-card");

        cards.forEach((card, i) => {

            let orderInput = card.querySelector(".option-order");

            if (!orderInput) {

                orderInput = document.createElement("input");

                orderInput.type = "hidden";

                orderInput.className = "option-order";

                orderInput.name = `order_${i + 1}`;

                card.appendChild(orderInput);

            }

            orderInput.value = i + 1;

        });

    }

    // =====================================================
    // RENUMBER
    // =====================================================

    function renumberOptions() {

        const cards = container.querySelectorAll(".option-card");

        optionIndex = 0;

        cards.forEach(card => {

            optionIndex++;

            const letter = getLetter(optionIndex);

            card.dataset.index = optionIndex;

            const title = card.querySelector("h5");

            if (title) {

                title.innerHTML = letter;

            }

            const textInput = card.querySelector(
                'input[type="text"]'
            );

            if (textInput) {

                textInput.placeholder =
                    "Option " + letter;

                textInput.name =
                    "option_" + optionIndex;

            }

            const checkbox = card.querySelector(
                '.form-check-input'
            );

            if (checkbox) {

                checkbox.name =
                    "correct_" + optionIndex;

            }

            const hiddenId = card.querySelector(
                'input[type="hidden"]'
            );

            if (hiddenId) {

                hiddenId.name =
                    "option_id_" + optionIndex;

            }

        });

        updateOrderFields();

    }

    // =====================================================
    // SORTABLE (Drag & Drop)
    // =====================================================

    if (window.Sortable) {

        new Sortable(container, {

            animation: 180,

            ghostClass: "bg-light",

            handle: ".card-body",

            onEnd() {

                renumberOptions();

            }

        });

    }

    // =====================================================
    // AUTO UPDATE AFTER ADD
    // =====================================================

    const oldCreateOption = createOption;

    createOption = function(data = {}) {

        oldCreateOption(data);

        renumberOptions();

    };


        // =====================================================
    // DUPLICATE OPTION VALIDATION
    // =====================================================

    function validateDuplicateOptions() {

        const inputs = container.querySelectorAll(
            'input[type="text"]'
        );

        const values = [];

        for (const input of inputs) {

            const value = input.value
                .trim()
                .toLowerCase();

            if (!value) {
                continue;
            }

            if (values.includes(value)) {

                alert(
                    "Bir xil Answer Option kiritish mumkin emas."
                );

                input.focus();

                return false;

            }

            values.push(value);

        }

        return true;

    }

    function loadOptions(options) {

        existingOptions = [];

        clearOptions();

        if (
            typeSelect.value === "essay" ||
            typeSelect.value === "short_text" ||
            typeSelect.value === "code"
        ) {
            return;
        }

        (options || []).forEach(function(option) {

            createOption({
                text: option.text,
                correct: option.is_correct,
            });

        });

        renumberOptions();

    }

    // =====================================================
    // TRIM INPUTS
    // =====================================================

    function trimInputs() {

        container
            .querySelectorAll('input[type="text"]')
            .forEach(input => {

                input.value = input.value.trim();

            });

    }

    // =====================================================
    // TRUE/FALSE AUTO TEXT
    // =====================================================

    function normalizeTrueFalse() {

        if (typeSelect.value !== "true_false") {
            return;
        }

        const inputs = container.querySelectorAll(
            'input[type="text"]'
        );

        if (inputs.length >= 2) {

            inputs[0].value = "True";

            inputs[1].value = "False";

            inputs[0].readOnly = true;

            inputs[1].readOnly = true;

        }

    }

    // =====================================================
    // BEFORE SUBMIT
    // =====================================================

    form.addEventListener(

        "submit",

        function(e){

            trimInputs();

            normalizeTrueFalse();

            if (!validateDuplicateOptions()) {

                e.preventDefault();

                return;

            }

        }

    );

    // =====================================================
    // INITIALIZE
    // =====================================================

    normalizeTrueFalse();


        // =====================================================
    // INITIAL RENDER
    // =====================================================

    renderBuilder();

    // =====================================================
    // INITIAL ORDER
    // =====================================================

    renumberOptions();

    // =====================================================
    // WINDOW DEBUG
    // =====================================================

    window.QuestionBuilder = {

        render: renderBuilder,

        addOption: addNewOption,

        renumber: renumberOptions,

        refresh: refreshLetters,

        loadOptions: loadOptions

    };

});