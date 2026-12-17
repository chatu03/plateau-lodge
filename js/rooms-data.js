/* =====================================================================
   ROOMS DATA — Petauke Plateau
   3 room types for the prototype grid.
   ===================================================================== */

const rooms = [
  {
    id: 1,
    name: "Sunrise Chalet",
    price: 600,
    capacity: 2,
    size: "45m²",
    description: "Perched on the eastern edge, wake up to the first rays painting the valley gold. Private deck with hammock.",
    image: "images/room2.webp",  // ← Fixed: removed space
    amenities: ["King Bed", "Private Deck", "En-suite Bath", "Ceiling Fan"]
  },
  {
    id: 2,
    name: "Baobab Suite",
    price: 1000,
    capacity: 4,
    size: "70m²",
    description: "Nestled under a centuries-old baobab tree. Spacious living area, perfect for families or small groups.",
    image: "images/room1.webp",  // ← Already correct
    amenities: ["2 Queen Beds", "Living Area", "Kitchenette", "Outdoor Shower"]
  },
  {
    id: 3,
    name: "Valley View Villa",
    price: 850,
    capacity: 6,
    size: "120m²",
    description: "Our premium offering—two bedrooms, a plunge pool, and an uninterrupted 180° view of the Luangwa Valley.",
    image: "images/home page.webp",  // ← Already correct
    amenities: ["2 Bedrooms", "Plunge Pool", "Full Kitchen", "BBQ Area", "Panoramic Deck"]
  }
];