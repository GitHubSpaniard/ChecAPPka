function changeInput(element) {
    $(".flash-message").remove();

    $(".tab-button").removeClass("active");
    $(element).addClass("active");

    $(".form").hide();
    $(`#form-${$(element).attr("id").slice(4)}`).css("display", "flex");
}