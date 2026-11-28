document.addEventListener(
    "DOMContentLoaded",
    function () {

        const ctx =
            document.getElementById(
                "progressChart"
            );

        if (!ctx) return;

        new Chart(ctx, {

            type: "doughnut",

            data: {

                labels: [

                    "Tugallangan",
                    "Qolgan"

                ],

                datasets: [{

                    data: [

                        progressValue,

                        remainingValue

                    ],

                    borderWidth: 1

                }]
            },

            options: {

                responsive: true,

                plugins: {

                    legend: {

                        position: "bottom"

                    }
                }
            }
        });

    }
);