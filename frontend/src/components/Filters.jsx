export default function Filters({
  categories,
  category,
  onCategoryChange,
  dateFrom,
  onDateFromChange,
  dateTo,
  onDateToChange,
  disabled,
}) {
  return (
    <div className="filters" aria-label="Search filters">
      <label className="filter-field">
        <span className="sr-only">Category</span>
        <select
          aria-label="Category"
          value={category}
          onChange={(e) => onCategoryChange(e.target.value)}
          disabled={disabled}
        >
          <option value="all">All</option>
          {categories.map((cat) => (
            <option key={cat} value={cat}>
              {cat}
            </option>
          ))}
        </select>
      </label>

      <label className="filter-field">
        <span className="filter-label">From</span>
        <input
          type="date"
          aria-label="From date"
          value={dateFrom}
          onChange={(e) => onDateFromChange(e.target.value)}
          disabled={disabled}
        />
      </label>

      <label className="filter-field">
        <span className="filter-label">To</span>
        <input
          type="date"
          aria-label="To date"
          value={dateTo}
          onChange={(e) => onDateToChange(e.target.value)}
          disabled={disabled}
        />
      </label>
    </div>
  );
}
