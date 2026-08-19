document.addEventListener("DOMContentLoaded", function () {
    const providerSelects = document.querySelectorAll("[data-provider-select]");
    providerSelects.forEach(function (select) {
        select.addEventListener("change", function () {
            const targetId = select.dataset.target;
            const target = document.getElementById(targetId);
            if (target) target.form.submit();
        });
    });

    document.querySelectorAll("[data-confirm]").forEach(function (button) {
        button.addEventListener("click", function (event) {
            if (!confirm(button.dataset.confirm)) {
                event.preventDefault();
            }
        });
    });
});
