/* 交互脚本：仅做界面增强，所有业务校验都在服务端完成 */
document.addEventListener("DOMContentLoaded", function () {
  // 用户菜单开合
  document.querySelectorAll("[data-menu-toggle]").forEach(function (btn) {
    btn.addEventListener("click", function (event) {
      event.stopPropagation();
      var menu = btn.parentElement.querySelector("[data-menu]");
      if (menu) menu.classList.toggle("open");
    });
  });
  document.addEventListener("click", function () {
    document.querySelectorAll("[data-menu].open").forEach(function (menu) {
      menu.classList.remove("open");
    });
  });

  // 危险操作二次确认（文案由服务端模板提供中文）
  document.querySelectorAll("[data-confirm]").forEach(function (el) {
    if (el.tagName === "FORM") {
      el.addEventListener("submit", function (event) {
        if (!window.confirm(el.getAttribute("data-confirm"))) event.preventDefault();
      });
    } else {
      el.addEventListener("click", function (event) {
        if (!window.confirm(el.getAttribute("data-confirm"))) event.preventDefault();
      });
    }
  });

  // 图片上传预览
  var fileInput = document.querySelector("[data-image-input]");
  if (fileInput) {
    fileInput.addEventListener("change", function () {
      var preview = document.querySelector("[data-image-preview]");
      if (!preview) return;
      preview.innerHTML = "";
      Array.prototype.slice.call(fileInput.files, 0, 4).forEach(function (file) {
        var img = document.createElement("img");
        img.src = URL.createObjectURL(file);
        preview.appendChild(img);
      });
    });
  }

  // 商品图集切换
  document.querySelectorAll("[data-gallery]").forEach(function (gallery) {
    var main = gallery.querySelector("[data-gallery-main]");
    var thumbs = gallery.querySelectorAll("[data-thumb]");
    thumbs.forEach(function (thumb) {
      thumb.addEventListener("click", function () {
        if (!main) return;
        main.src = thumb.getAttribute("data-src");
        thumbs.forEach(function (item) { item.classList.remove("active"); });
        thumb.classList.add("active");
      });
    });
  });

  // 模态框
  document.querySelectorAll("[data-open-modal]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var dialog = document.getElementById(btn.getAttribute("data-open-modal"));
      if (dialog && dialog.showModal) dialog.showModal();
    });
  });
  document.querySelectorAll("[data-close-modal]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var dialog = btn.closest("dialog");
      if (dialog) dialog.close();
    });
  });
});
