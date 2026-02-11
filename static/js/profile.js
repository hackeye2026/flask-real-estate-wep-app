
const input = document.querySelectorAll(".form-control1");

input.forEach(function(element) {
element.addEventListener("click", function() {
    if (this.value.length > 0) {
        this.readOnly = true; // lock field
}
});
})

const uploadBtn = document.getElementById("uploadBtn");
const fileInput = document.getElementById("fileInput");
const profilePic = document.getElementById("profilePic");

// Open file picker when camera icon is clicked
uploadBtn.addEventListener("click", function(e) {
  e.preventDefault();
  fileInput.click();
});

// Preview uploaded image
fileInput.addEventListener("change", async function() {
  const file = this.files[0];
  if (!file) return;

  // Only allow images
  const allowed = ["image/jpeg", "image/png", "image/webp"];
  if (!allowed.includes(file.type)) {
    alert("Only JPG, PNG, WEBP images are allowed.");
    fileInput.value = "";
    return;
  }

  const reader = new FileReader();
  reader.onload = () => {
    profilePic.src = reader.result;
  };
  reader.readAsDataURL(file);

  // Upload file to server
  const formData = new FormData();
  formData.append('file', file);

  try {
    const response = await fetch('/auth/upload', {
      method: 'POST',
      body: formData
    });
    
    const data = await response.json();
    
    if (response.ok && data.success) {
      console.log('Profile picture uploaded successfully:', data.filename);
      // Update the image src to show the uploaded file
      profilePic.src = `/static/uploads/${data.filename}`;
    } else {
      alert('Error uploading image: ' + (data.error || 'Unknown error'));
      fileInput.value = "";
    }
  } catch (error) {
    console.error('Upload error:', error);
    alert('Error uploading image: ' + error.message);
    fileInput.value = "";
  }
});
