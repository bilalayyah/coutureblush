export const categories = [
  { slug: 'nail-art', name: 'Nail Art', blurb: 'Easy nail designs, manicure tips and polish ideas you can do at home.' },
  { slug: 'hairstyles', name: 'Hairstyles', blurb: 'Everyday hairstyles, braids, buns and hair care for every hair type.' },
  { slug: 'mehndi-designs', name: 'Mehndi Designs', blurb: 'Beautiful henna patterns for hands and feet, from simple to bridal.' },
  { slug: 'colors', name: 'Colors', blurb: 'Colour palettes, shade guides and colour combinations for fashion and beauty.' },
  { slug: 'trends', name: 'Trends', blurb: 'What is new in fashion and beauty right now, explained simply.' },
  { slug: 'makeup', name: 'Makeup', blurb: 'Makeup looks, techniques and product guides for beginners and beyond.' },
  { slug: 'skincare', name: 'Skincare', blurb: 'Simple skincare routines, skin care tips and honest product guidance.' },
];

export function getCategory(slug) {
  return categories.find((c) => c.slug === slug);
}
