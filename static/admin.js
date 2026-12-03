$(document).ready(function () {
    // Walidacja godzin przed wysłaniem formularza
    $("#create-class-form").on("submit", function (event) {
        let startTime = $("#start-time").val();
        let endTime = $("#end-time").val();

        if (startTime && endTime && endTime <= startTime) {
            alert("Godzina zakończenia zajęć musi być późniejsza niż rozpoczęcia!");
            event.preventDefault();
        }
    });

    // Potwierdzenie przed usunięciem zajęć
    $(".delete-form").on("submit", function (event) {
        let confirmed = confirm("Czy na pewno chcesz usunąć te zajęcia wraz ze wszystkimi zapisami?");
        if (!confirmed) {
            event.preventDefault();
        }
    });

    let timer = $("#timer");
    if (!timer.length) return;

    let deadline = new Date(timer.data("deadline").replace(" ", "T"));

    function tick() {
        let diff = Math.floor((deadline - new Date()) / 1000);

        if (diff <= 0) {
            clearInterval(interval);
            return location.reload();
        }

        let d = Math.floor(diff / 86400);
        let h = Math.floor((diff % 86400) / 3600);
        let m = Math.floor((diff % 3600) / 60);
        let s = diff % 60;

        if (d <= 0) {
            timer.text(`Do końca: ${h}h ${m}m ${s}s`);
        }
        else {
            timer.text(`Do końca: ${d}d ${h}h ${m}m ${s}s`);
        }
    }

    let interval = setInterval(tick, 1000);
    tick();
});