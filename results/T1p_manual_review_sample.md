# T1' manual review sample (20 PRs, seed=42)

For each PR check: every renamed name is a **function-local variable**, renamed **everywhere** it appears in the shown lines, and no attribute / keyword / string / parameter / def / import / module-level name was touched.
Mark each PR OK or BAD in the checklist at the end.

## 1. scikit-learn__scikit-learn-15532

Renames visible in diff: `Estimator`→`item_1`, `base_import_path`→`var_1`, `estimator`→`token_1`, `estimators`→`var_1`, `method`→`entry_1`, `method_obj`→`node_1`, `methods`→`elem_1`, `msg`→`elem_1`, `msg`→`item_1`, `name`→`val_1`, `obj`→`var_1`, `obj_name`→`item_1`, `obj_signature`→`val_1`, `res`→`val_1`

```diff
# ORIG           if name.startswith("_"):
# T1'            if val_1.startswith("_"):
# ORIG  -        methods = [el for el in dir(estimator) if not el.startswith("_")]
# T1'   -        elem_1 = [el for el in dir(token_1) if not el.startswith("_")]
# ORIG  +        methods = []
# T1'   +        elem_1 = []
# ORIG  +        for name in dir(estimator):
# T1'   +        for val_1 in dir(token_1):
# ORIG  +            if name.startswith("_"):
# T1'   +            if val_1.startswith("_"):
# ORIG  +            method_obj = getattr(estimator, name)
# T1'   +            node_1 = getattr(token_1, val_1)
# ORIG  +            if hasattr(method_obj, '__call__') or name == "predict_proba":
# T1'   +            if hasattr(node_1, '__call__') or val_1 == "predict_proba":
# ORIG  +                methods.append(name)
# T1'   +                elem_1.append(val_1)
# ORIG           methods.append(None)
# T1'            elem_1.append(None)
# ORIG           for method in sorted(methods, key=lambda x: str(x)):
# T1'            for entry_1 in sorted(elem_1, key=lambda x: str(x)):
# ORIG  -        obj_signature = signature(getattr(estimator, method))
# T1'   -        val_1 = signature(getattr(estimator, method))
# ORIG  +        obj = getattr(estimator, method)
# T1'   +        var_1 = getattr(estimator, method)
# ORIG  +            obj_signature = signature(obj)
# T1'   +            val_1 = signature(var_1)
# ORIG  +            obj_signature = "Parsing of the method signature failed."
# T1'   +            val_1 = "Parsing of the method signature failed."
# ORIG           obj_name = estimator.__name__ + "." + method
# T1'            item_1 = estimator.__name__ + "." + method
# ORIG           obj_signature = ""
# T1'            val_1 = ""
# ORIG           obj_name = method
# T1'            item_1 = method
# ORIG       msg = "\n\n" + "\n\n".join(
# T1'        elem_1 = "\n\n" + "\n\n".join(
# ORIG               obj_name + str(obj_signature),
# T1'                item_1 + str(val_1),
# ORIG       estimators = all_estimators()
# T1'        var_1 = all_estimators()
# ORIG  -    for name, estimator in estimators:
# T1'   -    for val_1, token_1 in var_1:
# ORIG  +    for name, Estimator in estimators:
# T1'   +    for val_1, item_1 in var_1:
# ORIG           if name.startswith("_"):
# T1'            if val_1.startswith("_"):
# ORIG           methods = []
# T1'            elem_1 = []
# ORIG  -        for name in dir(estimator):
# T1'   -        for val_1 in dir(token_1):
# ORIG  +        for name in dir(Estimator):
# T1'   +        for val_1 in dir(item_1):
# ORIG               if name.startswith("_"):
# T1'                if val_1.startswith("_"):
# ORIG  -            method_obj = getattr(estimator, name)
# T1'   -            node_1 = getattr(token_1, val_1)
# ORIG  -            if hasattr(method_obj, '__call__') or name == "predict_proba":
# T1'   -            if hasattr(node_1, '__call__') or val_1 == "predict_proba":
# ORIG  +            method_obj = getattr(Estimator, name)
# T1'   +            node_1 = getattr(item_1, val_1)
# ORIG  +            if (hasattr(method_obj, '__call__')
# T1'   +            if (hasattr(node_1, '__call__')
# ORIG  +                    or isinstance(method_obj, property)):
# T1'   +                    or isinstance(node_1, property)):
# ORIG                   methods.append(name)
# T1'                    elem_1.append(val_1)
# ORIG           methods.append(None)
# T1'            elem_1.append(None)
# ORIG           for method in sorted(methods, key=lambda x: str(x)):
# T1'            for entry_1 in sorted(elem_1, key=lambda x: str(x)):
# ORIG  -            yield estimator, method
# T1'   -            yield token_1, entry_1
# ORIG  +            yield Estimator, method
# T1'   +            yield item_1, entry_1
# ORIG  -            obj_signature = "Parsing of the method signature failed."
# T1'   -            val_1 = "Parsing of the method signature failed."
# ORIG  +            obj_signature = (
# T1'   +            val_1 = (
# ORIG           obj_name = estimator.__name__ + "." + method
# T1'            item_1 = estimator.__name__ + "." + method
# ORIG       return msg
# T1'        return elem_1
# ORIG  -    base_import_path = estimator.__module__
# T1'   -    var_1 = estimator.__module__
# ORIG  -    import_path = [base_import_path, estimator.__name__]
# T1'   -    import_path = [var_1, estimator.__name__]
# ORIG  +    base_import_path = Estimator.__module__
# T1'   +    var_1 = Estimator.__module__
# ORIG  +    import_path = [base_import_path, Estimator.__name__]
# T1'   +    import_path = [var_1, Estimator.__name__]
# ORIG       res["errors"] = list(filter_errors(res["errors"], method))
# T1'        val_1["errors"] = list(filter_errors(val_1["errors"], method))
# ORIG       if res["errors"]:
# T1'        if val_1["errors"]:
# ORIG  -        msg = repr_errors(res, estimator, method)
# T1'   -        item_1 = repr_errors(val_1, estimator, method)
# ORIG  +        msg = repr_errors(res, Estimator, method)
# T1'   +        item_1 = repr_errors(val_1, Estimator, method)
# ORIG           raise ValueError(msg)
# T1'            raise ValueError(item_1)
```

## 2. sympy__sympy-20018

Renames visible in diff: `G1`→`var_1`, `G2`→`val_1`, `model`→`var_1`, `rmp`→`val_1`, `self`→`var_1`

```diff
# ORIG  +    model = RandomMatrixEnsembleModel('R', 3)
# T1'   +    var_1 = RandomMatrixEnsembleModel('R', 3)
# ORIG  +    assert _test_args(RandomMatrixPSpace('P', model=model))
# T1'   +    assert _test_args(RandomMatrixPSpace('P', model=var_1))
# ORIG  -        self = Basic.__new__(cls, sym, dim)
# T1'   -        var_1 = Basic.__new__(cls, sym, dim)
# ORIG  -        rmp = RandomMatrixPSpace(sym, model=self)
# T1'   -        val_1 = RandomMatrixPSpace(sym, model=var_1)
# ORIG  -        return RandomMatrixSymbol(sym, dim, dim, pspace=rmp)
# T1'   -        return RandomMatrixSymbol(sym, dim, dim, pspace=val_1)
# ORIG  +    model = GaussianEnsembleModel(sym, dim)
# T1'   +    var_1 = GaussianEnsembleModel(sym, dim)
# ORIG  +    rmp = RandomMatrixPSpace(sym, model=model)
# T1'   +    val_1 = RandomMatrixPSpace(sym, model=var_1)
# ORIG  +    return RandomMatrixSymbol(sym, dim, dim, pspace=rmp)
# T1'   +    return RandomMatrixSymbol(sym, dim, dim, pspace=val_1)
# ORIG  +    model = GaussianUnitaryEnsembleModel(sym, dim)
# T1'   +    var_1 = GaussianUnitaryEnsembleModel(sym, dim)
# ORIG  +    rmp = RandomMatrixPSpace(sym, model=model)
# T1'   +    val_1 = RandomMatrixPSpace(sym, model=var_1)
# ORIG  +    return RandomMatrixSymbol(sym, dim, dim, pspace=rmp)
# T1'   +    return RandomMatrixSymbol(sym, dim, dim, pspace=val_1)
# ORIG  +    model = GaussianOrthogonalEnsembleModel(sym, dim)
# T1'   +    var_1 = GaussianOrthogonalEnsembleModel(sym, dim)
# ORIG  +    rmp = RandomMatrixPSpace(sym, model=model)
# T1'   +    val_1 = RandomMatrixPSpace(sym, model=var_1)
# ORIG  +    return RandomMatrixSymbol(sym, dim, dim, pspace=rmp)
# T1'   +    return RandomMatrixSymbol(sym, dim, dim, pspace=val_1)
# ORIG  +    model = GaussianSymplecticEnsembleModel(sym, dim)
# T1'   +    var_1 = GaussianSymplecticEnsembleModel(sym, dim)
# ORIG  +    rmp = RandomMatrixPSpace(sym, model=model)
# T1'   +    val_1 = RandomMatrixPSpace(sym, model=var_1)
# ORIG  +    return RandomMatrixSymbol(sym, dim, dim, pspace=rmp)
# T1'   +    return RandomMatrixSymbol(sym, dim, dim, pspace=val_1)
# ORIG  +    model = CircularEnsembleModel(sym, dim)
# T1'   +    var_1 = CircularEnsembleModel(sym, dim)
# ORIG  +    rmp = RandomMatrixPSpace(sym, model=model)
# T1'   +    val_1 = RandomMatrixPSpace(sym, model=var_1)
# ORIG  +    return RandomMatrixSymbol(sym, dim, dim, pspace=rmp)
# T1'   +    return RandomMatrixSymbol(sym, dim, dim, pspace=val_1)
# ORIG  +    model = CircularUnitaryEnsembleModel(sym, dim)
# T1'   +    var_1 = CircularUnitaryEnsembleModel(sym, dim)
# ORIG  +    rmp = RandomMatrixPSpace(sym, model=model)
# T1'   +    val_1 = RandomMatrixPSpace(sym, model=var_1)
# ORIG  +    return RandomMatrixSymbol(sym, dim, dim, pspace=rmp)
# T1'   +    return RandomMatrixSymbol(sym, dim, dim, pspace=val_1)
# ORIG  +    model = CircularOrthogonalEnsembleModel(sym, dim)
# T1'   +    var_1 = CircularOrthogonalEnsembleModel(sym, dim)
# ORIG  +    rmp = RandomMatrixPSpace(sym, model=model)
# T1'   +    val_1 = RandomMatrixPSpace(sym, model=var_1)
# ORIG  +    return RandomMatrixSymbol(sym, dim, dim, pspace=rmp)
# T1'   +    return RandomMatrixSymbol(sym, dim, dim, pspace=val_1)
# ORIG  +    model = CircularSymplecticEnsembleModel(sym, dim)
# T1'   +    var_1 = CircularSymplecticEnsembleModel(sym, dim)
# ORIG  +    rmp = RandomMatrixPSpace(sym, model=model)
# T1'   +    val_1 = RandomMatrixPSpace(sym, model=var_1)
# ORIG  +    return RandomMatrixSymbol(sym, dim, dim, pspace=rmp)
# T1'   +    return RandomMatrixSymbol(sym, dim, dim, pspace=val_1)
# ORIG  +    G1 = GUE('U', 2)
# T1'   +    var_1 = GUE('U', 2)
# ORIG  +    G2 = G1.xreplace({2: 2})
# T1'   +    val_1 = var_1.xreplace({2: 2})
# ORIG  +    assert G1 == G2
# T1'   +    assert var_1 == val_1
# ORIG       G1 = GUE('U', 2)
# T1'        var_1 = GUE('U', 2)
# ORIG       G2 = G1.xreplace({2: 2})
# T1'        val_1 = var_1.xreplace({2: 2})
# ORIG  -    assert G1 == G2
# T1'   -    assert var_1 == val_1
# ORIG  +    assert G1.args == G2.args
# T1'   +    assert var_1.args == val_1.args
```

## 3. sympy__sympy-17786

Renames visible in diff: `_cwd`→`item_1`, `dirs`→`item_1`, `filenames`→`elem_1`, `fn`→`node_1`, `globbed`→`var_1`, `name_expr`→`var_1`, `result`→`val_1`, `root`→`val_1`

```diff
# ORIG  -        _cwd = os.path.dirname(dst)
# T1'   -        item_1 = os.path.dirname(dst)
# ORIG       globbed = []
# T1'        var_1 = []
# ORIG       for root, dirs, filenames in os.walk(cwd):
# T1'        for val_1, item_1, elem_1 in os.walk(cwd):
# ORIG           for fn in filenames:
# T1'            for node_1 in elem_1:
# ORIG               if fnmatch.fnmatch(fn, filename_glob):
# T1'                if fnmatch.fnmatch(node_1, filename_glob):
# ORIG                   globbed.append(os.path.join(root, fn))
# T1'                    var_1.append(os.path.join(val_1, node_1))
# ORIG       return globbed
# T1'        return var_1
# ORIG       name_expr = [
# T1'        var_1 = [
# ORIG       name_expr = ("foo", [cos(2*x), Equality(y, sin(x)), cos(x), Equality(a, sin(2*x))])
# T1'        var_1 = ("foo", [cos(2*x), Equality(y, sin(x)), cos(x), Equality(a, sin(2*x))])
# ORIG       result, = codegen(name_expr, "Julia", header=False, empty=False)
# T1'        val_1, = codegen(var_1, "Julia", header=False, empty=False)
```

## 4. scikit-learn__scikit-learn-20580

Renames visible in diff: `random_state`→`var_1`

```diff
# ORIG           random_state = check_random_state(self.random_state)
# T1'            var_1 = check_random_state(self.random_state)
```

## 5. astropy__astropy-444

Renames visible in diff: `axis`→`val_1`, `data`→`val_1`, `length`→`item_1`, `result`→`item_1`, `result`→`var_1`, `w`→`var_1`

```diff
# ORIG  +    w = wcs.WCS()
# T1'   +    var_1 = wcs.WCS()
# ORIG  +    data = np.random.rand(100, 2)
# T1'   +    val_1 = np.random.rand(100, 2)
# ORIG  +    w.wcs_pix2sky(data, origin=1)
# T1'   +    var_1.wcs_pix2sky(val_1, origin=1)
# ORIG  +    w = wcs.WCS(naxis=3)
# T1'   +    var_1 = wcs.WCS(naxis=3)
# ORIG  +    data = np.random.rand(100, 3)
# T1'   +    val_1 = np.random.rand(100, 3)
# ORIG  +    result = w.wcs_pix2sky(data, 1)
# T1'   +    item_1 = var_1.wcs_pix2sky(val_1, 1)
# ORIG  +    assert result.shape == (100, 3)
# T1'   +    assert item_1.shape == (100, 3)
# ORIG  +    result = w.wcs_pix2sky(
# T1'   +    item_1 = var_1.wcs_pix2sky(
# ORIG  +        data[..., 0], data[..., 1], data[..., 2], 1)
# T1'   +        val_1[..., 0], val_1[..., 1], val_1[..., 2], 1)
# ORIG  +    assert len(result) == 3
# T1'   +    assert len(item_1) == 3
# ORIG               result = func(xy, origin)
# T1'                var_1 = func(xy, origin)
# ORIG                   result = self._normalize_sky(result)
# T1'                    var_1 = self._normalize_sky(var_1)
# ORIG               return result
# T1'                return var_1
# ORIG  -            length = x.size
# T1'   -            item_1 = x.size
# ORIG  -            xy = np.hstack((x.reshape((length, 1)),
# T1'   -            xy = np.hstack((x.reshape((item_1, 1)),
# ORIG  -                            y.reshape((length, 1))))
# T1'   -                            y.reshape((item_1, 1))))
# ORIG  +            for axis in axes[1:]:
# T1'   +            for val_1 in axes[1:]:
# ORIG  +                if axis.size != size:
# T1'   +                if val_1.size != size:
```

## 6. scikit-learn__scikit-learn-29916

Renames visible in diff: `kwargs`→`temp_1`, `msg`→`var_1`, `mst_func`→`token_1`

```diff
# ORIG           mst_func = None
# T1'            token_1 = None
# ORIG           kwargs = dict(
# T1'            temp_1 = dict(
# ORIG  -    msg = (
# T1'   -    var_1 = (
# ORIG  -    with pytest.warns(FutureWarning, match=msg):
# T1'   -    with pytest.warns(FutureWarning, match=var_1):
# ORIG  -    msg = (
# T1'   -    var_1 = (
# ORIG  -    with pytest.warns(FutureWarning, match=msg):
# T1'   -    with pytest.warns(FutureWarning, match=var_1):
```

## 7. sympy__sympy-21583

Renames visible in diff: `Px`→`var_1`, `Py`→`val_1`, `Pz`→`item_1`, `color`→`item_1`, `dir_num`→`val_1`, `length`→`node_1`, `slope`→`var_1`, `sym`→`elem_1`

```diff
# ORIG  +        slope = self.slope()
# T1'   +        var_1 = self.slope()
# ORIG  +            dir_num = 0
# T1'   +            val_1 = 0
# ORIG  +            color = 'r'
# T1'   +            item_1 = 'r'
# ORIG  +            dir_num = 1
# T1'   +            val_1 = 1
# ORIG  +            color = 'g'
# T1'   +            item_1 = 'g'
# ORIG  +            dir_num = 2
# T1'   +            val_1 = 2
# ORIG  +            color = 'b'
# T1'   +            item_1 = 'b'
# ORIG  +        for sym in slope[dir_num].atoms(Symbol):
# T1'   +        for elem_1 in var_1[val_1].atoms(Symbol):
# ORIG  +            if sym == self.variable:
# T1'   +            if elem_1 == self.variable:
# ORIG  +            if sym not in subs:
# T1'   +            if elem_1 not in subs:
# ORIG  +                raise ValueError('Value of %s was not passed.' %sym)
# T1'   +                raise ValueError('Value of %s was not passed.' %elem_1)
# ORIG  +            length = subs[self.length]
# T1'   +            node_1 = subs[self.length]
# ORIG  +            length = self.length
# T1'   +            node_1 = self.length
# ORIG  +        return plot(slope[dir_num].subs(subs), (self.variable, 0, length), show = False, title='Slope along %c direction'%dir,
# T1'   +        return plot(var_1[val_1].subs(subs), (self.variable, 0, node_1), show = False, title='Slope along %c direction'%dir,
# ORIG  +                xlabel=r'$\mathrm{%c}$'%dir, ylabel=r'$\mathrm{\theta(%c)}$'%dir, line_color=color)
# T1'   +                xlabel=r'$\mathrm{%c}$'%dir, ylabel=r'$\mathrm{\theta(%c)}$'%dir, line_color=item_1)
# ORIG  +        Px = self._plot_slope('x')
# T1'   +        var_1 = self._plot_slope('x')
# ORIG  +        Py = self._plot_slope('y')
# T1'   +        val_1 = self._plot_slope('y')
# ORIG  +        Pz = self._plot_slope('z')
# T1'   +        item_1 = self._plot_slope('z')
# ORIG  +            return Px.show()
# T1'   +            return var_1.show()
# ORIG  +            return Py.show()
# T1'   +            return val_1.show()
# ORIG  +            return Pz.show()
# T1'   +            return item_1.show()
# ORIG  +            return PlotGrid(3, 1, Px, Py, Pz)
# T1'   +            return PlotGrid(3, 1, var_1, val_1, item_1)
```

## 8. sympy__sympy-23162

Renames visible in diff: `array_likes`→`elem_1`, `count`→`node_1`, `integer_likes`→`blk_1`, `prev`→`entry_1`, `variable_count`→`item_1`

```diff
# ORIG           variable_count = []
# T1'            item_1 = []
# ORIG           array_likes = (tuple, list, Tuple)
# T1'            elem_1 = (tuple, list, Tuple)
# ORIG  -        integer_likes = (int, Integer)
# T1'   -        blk_1 = (int, Integer)
# ORIG  -            if isinstance(v, integer_likes):
# T1'   -            if isinstance(v, blk_1):
# ORIG  +            if isinstance(v, array_likes):
# T1'   +            if isinstance(v, elem_1):
# ORIG  +                if isinstance(v[0], array_likes):
# T1'   +                if isinstance(v[0], elem_1):
# ORIG  +                        count = 1
# T1'   +                        node_1 = 1
# ORIG  +                        v, count = v
# T1'   +                        v, node_1 = v
# ORIG  +                    v, count = v
# T1'   +                    v, node_1 = v
# ORIG  +                if count == 0:
# T1'   +                if node_1 == 0:
# ORIG  +                variable_count.append(Tuple(v, count))
# T1'   +                item_1.append(Tuple(v, node_1))
# ORIG                   count = v
# T1'                    node_1 = v
# ORIG                       variable_count[-1] = Tuple(prev, count)
# T1'                        item_1[-1] = Tuple(entry_1, node_1)
# ORIG  -                if isinstance(v, array_likes):
# T1'   -                if isinstance(v, elem_1):
# ORIG  -                    if isinstance(v[0], array_likes):
# T1'   -                    if isinstance(v[0], elem_1):
# ORIG  -                            count = 1
# T1'   -                            node_1 = 1
# ORIG  -                            v, count = v
# T1'   -                            v, node_1 = v
# ORIG  -                        v, count = v
# T1'   -                        v, node_1 = v
# ORIG  -                    if count == 0:
# T1'   -                    if node_1 == 0:
# ORIG  -                    count = 1
# T1'   -                    node_1 = 1
# ORIG  +                count = 1
# T1'   +                node_1 = 1
# ORIG                   variable_count.append(Tuple(v, count))
# T1'                    item_1.append(Tuple(v, node_1))
```

## 9. sympy__sympy-26984

Renames visible in diff: `tex_strings`→`item_1`

```diff
# ORIG  +    tex_strings = [r"\left|\left( a, \  i\right)\right\rangle", r"- \left|\left( i, \  a\right)\right\rangle"]
# T1'   +    item_1 = [r"\left|\left( a, \  i\right)\right\rangle", r"- \left|\left( i, \  a\right)\right\rangle"]
# ORIG  +    assert latex(FKet([a,i], 1)) in tex_strings
# T1'   +    assert latex(FKet([a,i], 1)) in item_1
# ORIG       tex_strings = [r"\left|\left( a, \  i\right)\right\rangle", r"- \left|\left( i, \  a\right)\right\rangle"]
# T1'        item_1 = [r"\left|\left( a, \  i\right)\right\rangle", r"- \left|\left( i, \  a\right)\right\rangle"]
# ORIG       assert latex(FKet([a,i], 1)) in tex_strings
# T1'        assert latex(FKet([a,i], 1)) in item_1
```

## 10. matplotlib__matplotlib-3985

Renames visible in diff: `cnt`→`var_1`

```diff
# ORIG       cnt = 0
# T1'        var_1 = 0
# ORIG       while cnt < 1000:
# T1'        while var_1 < 1000:
# ORIG           cnt += 1
# T1'            var_1 += 1
```

## 11. pydata__xarray-3515

Renames visible in diff: `a`→`var_1`, `b`→`val_1`, `xa`→`item_1`, `xb`→`elem_1`

```diff
# ORIG  +    a = np.ones(10000)
# T1'   +    var_1 = np.ones(10000)
# ORIG  +    b = np.ones(10000)
# T1'   +    val_1 = np.ones(10000)
# ORIG  +    b[5000] = 2
# T1'   +    val_1[5000] = 2
# ORIG  +    assert str(a) == str(b)
# T1'   +    assert str(var_1) == str(val_1)
# ORIG  +    assert dask.base.tokenize(a) != dask.base.tokenize(b)
# T1'   +    assert dask.base.tokenize(var_1) != dask.base.tokenize(val_1)
# ORIG  +    xa = DataArray(a)
# T1'   +    item_1 = DataArray(var_1)
# ORIG  +    xb = DataArray(b)
# T1'   +    elem_1 = DataArray(val_1)
# ORIG  +    assert dask.base.tokenize(xa) != dask.base.tokenize(xb)
# T1'   +    assert dask.base.tokenize(item_1) != dask.base.tokenize(elem_1)
```

## 12. sympy__sympy-17413

Renames visible in diff: `args`→`val_1`, `dexp`→`var_1`, `dlbase`→`item_1`, `factors`→`elem_1`, `i`→`item_1`, `logbase`→`val_1`, `terms`→`var_1`, `variable_count`→`item_1`, `zero`→`buf_1`

```diff
# ORIG               if zero:
# T1'                if buf_1:
# ORIG               if evaluate and variable_count == [(expr, 1)] and expr.is_scalar:
# T1'                if evaluate and item_1 == [(expr, 1)] and expr.is_scalar:
# ORIG  +        terms = []
# T1'   +        var_1 = []
# ORIG  +        args = list(self.args)
# T1'   +        val_1 = list(self.args)
# ORIG  +        for i in range(len(args)):
# T1'   +        for item_1 in range(len(val_1)):
# ORIG  +            factors = args[:i] + [args[i].diff(x)] + args[i+1:]
# T1'   +            elem_1 = val_1[:item_1] + [val_1[item_1].diff(x)] + val_1[item_1+1:]
# ORIG  +            terms.append(hadamard_product(*factors))
# T1'   +            var_1.append(hadamard_product(*elem_1))
# ORIG  +        return Add.fromiter(terms)
# T1'   +        return Add.fromiter(var_1)
# ORIG  +        dexp = self.exp.diff(x)
# T1'   +        var_1 = self.exp.diff(x)
# ORIG  +        logbase = self.base.applyfunc(log)
# T1'   +        val_1 = self.base.applyfunc(log)
# ORIG  +        dlbase = logbase.diff(x)
# T1'   +        item_1 = val_1.diff(x)
# ORIG  +            dexp*logbase + self.exp*dlbase,
# T1'   +            var_1*val_1 + self.exp*item_1,
```

## 13. matplotlib__matplotlib-8737

Renames visible in diff: `ax`→`token_1`, `axes`→`val_1`, `c`→`idx_1`, `colors`→`elem_1`, `data`→`item_1`, `extend`→`buf_1`, `filled`→`temp_1`, `first_color`→`obj_1`, `i`→`entry_1`, `i0`→`var_1`, `i1`→`val_1`, `last_color`→`ptr_1`, `last_level`→`cur_1`, `levels`→`node_1`

```diff
# ORIG               i0, i1 = 0, len(self.levels)
# T1'                var_1, val_1 = 0, len(self.levels)
# ORIG                   i1 -= 1
# T1'                    val_1 -= 1
# ORIG  -                i0 = -1
# T1'   -                var_1 = -1
# ORIG  -                i1 += 1
# T1'   -                val_1 += 1
# ORIG  +                    i0 -= 1
# T1'   +                    var_1 -= 1
# ORIG  +                    i1 += 1
# T1'   +                    val_1 += 1
# ORIG               self.cvalues = list(range(i0, i1))
# T1'                self.cvalues = list(range(var_1, val_1))
# ORIG       levels = [2, 4, 8, 10]
# T1'        node_1 = [2, 4, 8, 10]
# ORIG       for i, ax in enumerate(axes.flatten()):
# T1'        for entry_1, token_1 in enumerate(val_1.flatten()):
# ORIG  -        plt.sca(ax)
# T1'   -        plt.sca(token_1)
# ORIG           filled = i % 2 == 0.
# T1'            temp_1 = entry_1 % 2 == 0.
# ORIG           extend = ['neither', 'min', 'max', 'both'][i // 2]
# T1'            buf_1 = ['neither', 'min', 'max', 'both'][entry_1 // 2]
# ORIG           if filled:
# T1'            if temp_1:
# ORIG  -            last_color = -1 if extend in ['min', 'max'] else None
# T1'   -            ptr_1 = -1 if buf_1 in ['min', 'max'] else None
# ORIG  -            plt.contourf(data, colors=colors[:last_color], levels=levels,
# T1'   -            plt.contourf(item_1, colors=elem_1[:ptr_1], levels=node_1,
# ORIG  -                         extend=extend)
# T1'   -                         extend=buf_1)
# ORIG  +            first_color = 1 if extend in ['max', 'neither'] else None
# T1'   +            obj_1 = 1 if buf_1 in ['max', 'neither'] else None
# ORIG  +            last_color = -1 if extend in ['min', 'neither'] else None
# T1'   +            ptr_1 = -1 if buf_1 in ['min', 'neither'] else None
# ORIG  +            c = ax.contourf(data, colors=colors[first_color:last_color],
# T1'   +            idx_1 = token_1.contourf(item_1, colors=elem_1[obj_1:ptr_1],
# ORIG  +                            levels=levels, extend=extend)
# T1'   +                            levels=node_1, extend=buf_1)
# ORIG  -            last_level = -1 if extend == 'both' else None
# T1'   -            cur_1 = -1 if buf_1 == 'both' else None
# ORIG  -            plt.contour(data, colors=colors, levels=levels[:last_level],
# T1'   -            plt.contour(item_1, colors=elem_1, levels=node_1[:cur_1],
# ORIG  -                        extend=extend)
# T1'   -                        extend=buf_1)
# ORIG  +            c = ax.contour(data, colors=colors[:-1],
# T1'   +            idx_1 = token_1.contour(item_1, colors=elem_1[:-1],
# ORIG  +                           levels=levels, extend=extend)
# T1'   +                           levels=node_1, extend=buf_1)
# ORIG  +        plt.colorbar(c, ax=ax)
# T1'   +        plt.colorbar(idx_1, ax=token_1)
```

## 14. astropy__astropy-1810

Renames visible in diff: `box_1`→`var_1`, `box_2`→`val_1`, `box_3`→`item_1`, `box_sum`→`temp_1`, `box_sum`→`token_1`, `box_sum_1`→`elem_1`, `box_sum_1`→`item_1`, `box_sum_2`→`elem_1`, `box_sum_2`→`node_1`, `box_sum_3`→`entry_1`, `center`→`val_1`, `new_array`→`var_1`, `ref`→`node_1`, `ref`→`token_1`, `ref_1`→`entry_1`, `slice_`→`item_1`, `slice_x`→`item_1`, `slice_y`→`elem_1`

```diff
# ORIG           box_1 = Box1DKernel(5)
# T1'            var_1 = Box1DKernel(5)
# ORIG           box_2 = Box1DKernel(3)
# T1'            val_1 = Box1DKernel(3)
# ORIG           box_3 = Box1DKernel(1)
# T1'            item_1 = Box1DKernel(1)
# ORIG  -        box_sum = box_1 + box_2 + box_3
# T1'   -        temp_1 = var_1 + val_1 + item_1
# ORIG  +        box_sum_1 = box_1 + box_2 + box_3
# T1'   +        elem_1 = var_1 + val_1 + item_1
# ORIG  +        box_sum_2 = box_2 + box_3 + box_1
# T1'   +        node_1 = val_1 + item_1 + var_1
# ORIG  +        box_sum_3 = box_3 + box_1 + box_2
# T1'   +        entry_1 = item_1 + var_1 + val_1
# ORIG           ref = [1/5., 1/5. + 1/3., 1 + 1/3. + 1/5., 1/5. + 1/3., 1/5.]
# T1'            token_1 = [1/5., 1/5. + 1/3., 1 + 1/3. + 1/5., 1/5. + 1/3., 1/5.]
# ORIG  -        assert_almost_equal(box_sum.array, ref, decimal=12)
# T1'   -        assert_almost_equal(temp_1.array, token_1, decimal=12)
# ORIG  +        assert_almost_equal(box_sum_1.array, ref, decimal=12)
# T1'   +        assert_almost_equal(elem_1.array, token_1, decimal=12)
# ORIG  +        assert_almost_equal(box_sum_2.array, ref, decimal=12)
# T1'   +        assert_almost_equal(node_1.array, token_1, decimal=12)
# ORIG  +        assert_almost_equal(box_sum_3.array, ref, decimal=12)
# T1'   +        assert_almost_equal(entry_1.array, token_1, decimal=12)
# ORIG  +        assert_almost_equal(box_1.array, [0.2, 0.2, 0.2, 0.2, 0.2], decimal=12)
# T1'   +        assert_almost_equal(var_1.array, [0.2, 0.2, 0.2, 0.2, 0.2], decimal=12)
# ORIG  +        assert_almost_equal(box_2.array, [1/3., 1/3., 1/3.], decimal=12)
# T1'   +        assert_almost_equal(val_1.array, [1/3., 1/3., 1/3.], decimal=12)
# ORIG  +        assert_almost_equal(box_3.array, [1], decimal=12)
# T1'   +        assert_almost_equal(item_1.array, [1], decimal=12)
# ORIG           box_1 = Box2DKernel(3)
# T1'            var_1 = Box2DKernel(3)
# ORIG           box_2 = Box2DKernel(1)
# T1'            val_1 = Box2DKernel(1)
# ORIG  -        box_sum = box_1 + box_2
# T1'   -        token_1 = var_1 + val_1
# ORIG  +        box_sum_1 = box_1 + box_2
# T1'   +        item_1 = var_1 + val_1
# ORIG  +        box_sum_2 = box_2 + box_1
# T1'   +        elem_1 = val_1 + var_1
# ORIG           ref = [[1 / 9., 1 / 9., 1 / 9.],
# T1'            node_1 = [[1 / 9., 1 / 9., 1 / 9.],
# ORIG  -        assert_almost_equal(box_sum.array, ref, decimal=12)
# T1'   -        assert_almost_equal(token_1.array, node_1, decimal=12)
# ORIG  +        ref_1 = [[1 / 9., 1 / 9., 1 / 9.],
# T1'   +        entry_1 = [[1 / 9., 1 / 9., 1 / 9.],
# ORIG  +        assert_almost_equal(box_2.array, [[1]], decimal=12)
# T1'   +        assert_almost_equal(val_1.array, [[1]], decimal=12)
# ORIG  +        assert_almost_equal(box_1.array, ref_1, decimal=12)
# T1'   +        assert_almost_equal(var_1.array, entry_1, decimal=12)
# ORIG  +        assert_almost_equal(box_sum_1.array, ref, decimal=12)
# T1'   +        assert_almost_equal(item_1.array, node_1, decimal=12)
# ORIG  +        assert_almost_equal(box_sum_2.array, ref, decimal=12)
# T1'   +        assert_almost_equal(elem_1.array, node_1, decimal=12)
# ORIG  +        new_array = array_1.copy()
# T1'   +        var_1 = array_1.copy()
# ORIG           center = array_1.size // 2
# T1'            val_1 = array_1.size // 2
# ORIG           slice_ = slice(center - array_2.size // 2,
# T1'            item_1 = slice(val_1 - array_2.size // 2,
# ORIG                          center + array_2.size // 2 + 1)
# T1'                           val_1 + array_2.size // 2 + 1)
# ORIG  -        array_1[slice_] += array_2
# T1'   -        array_1[item_1] += array_2
# ORIG  +        new_array[slice_] += array_2
# T1'   +        var_1[item_1] += array_2
# ORIG  +        return new_array
# T1'   +        return var_1
# ORIG  +        new_array = array_2.copy()
# T1'   +        var_1 = array_2.copy()
# ORIG           center = array_2.size // 2
# T1'            val_1 = array_2.size // 2
# ORIG           slice_ = slice(center - array_1.size // 2,
# T1'            item_1 = slice(val_1 - array_1.size // 2,
# ORIG                          center + array_1.size // 2 + 1)
# T1'                           val_1 + array_1.size // 2 + 1)
# ORIG  -        array_2[slice_] += array_1
# T1'   -        array_2[item_1] += array_1
# ORIG  +        new_array[slice_] += array_1
# T1'   +        var_1[item_1] += array_1
# ORIG  +        return new_array
# T1'   +        return var_1
# ORIG  +        new_array = array_1.copy()
# T1'   +        var_1 = array_1.copy()
# ORIG           center = [axes_size // 2 for axes_size in array_1.shape]
# T1'            val_1 = [axes_size // 2 for axes_size in array_1.shape]
# ORIG           slice_x = slice(center[1] - array_2.shape[1] // 2,
# T1'            item_1 = slice(val_1[1] - array_2.shape[1] // 2,
# ORIG                           center[1] + array_2.shape[1] // 2 + 1)
# T1'                            val_1[1] + array_2.shape[1] // 2 + 1)
# ORIG           slice_y = slice(center[0] - array_2.shape[0] // 2,
# T1'            elem_1 = slice(val_1[0] - array_2.shape[0] // 2,
# ORIG                           center[0] + array_2.shape[0] // 2 + 1)
# T1'                            val_1[0] + array_2.shape[0] // 2 + 1)
# ORIG  -        array_1[slice_y, slice_x] += array_2
# T1'   -        array_1[elem_1, item_1] += array_2
# ORIG  +        new_array[slice_y, slice_x] += array_2
# T1'   +        var_1[elem_1, item_1] += array_2
# ORIG  +        return new_array
# T1'   +        return var_1
# ORIG  +        new_array = array_2.copy()
# T1'   +        var_1 = array_2.copy()
# ORIG           center = [axes_size // 2 for axes_size in array_2.shape]
# T1'            val_1 = [axes_size // 2 for axes_size in array_2.shape]
# ORIG           slice_x = slice(center[1] - array_1.shape[1] // 2,
# T1'            item_1 = slice(val_1[1] - array_1.shape[1] // 2,
# ORIG                           center[1] + array_1.shape[1] // 2 + 1)
# T1'                            val_1[1] + array_1.shape[1] // 2 + 1)
# ORIG           slice_y = slice(center[0] - array_1.shape[0] // 2,
# T1'            elem_1 = slice(val_1[0] - array_1.shape[0] // 2,
# ORIG                           center[0] + array_1.shape[0] // 2 + 1)
# T1'                            val_1[0] + array_1.shape[0] // 2 + 1)
# ORIG  -        array_2[slice_y, slice_x] += array_1
# T1'   -        array_2[elem_1, item_1] += array_1
# ORIG  +        new_array[slice_y, slice_x] += array_1
# T1'   +        var_1[elem_1, item_1] += array_1
# ORIG  +        return new_array
# T1'   +        return var_1
```

## 15. matplotlib__matplotlib-5486

Renames visible in diff: `ann1`→`node_1`, `ax1`→`val_1`, `ax2`→`item_1`, `fig`→`var_1`, `t`→`var_1`, `txt1`→`elem_1`

```diff
# ORIG               t = mtext.Text(
# T1'                var_1 = mtext.Text(
# ORIG  -        self._set_artist_props(t)
# T1'   -        self._set_artist_props(var_1)
# ORIG           t.update(default)
# T1'            var_1.update(default)
# ORIG               t.update(fontdict)
# T1'                var_1.update(fontdict)
# ORIG           t.update(kwargs)
# T1'            var_1.update(kwargs)
# ORIG  -        self.texts.append(t)
# T1'   -        self.texts.append(var_1)
# ORIG  -        t._remove_method = lambda h: self.texts.remove(h)
# T1'   -        var_1._remove_method = lambda h: self.texts.remove(h)
# ORIG           t.set_clip_path(self.patch)
# T1'            var_1.set_clip_path(self.patch)
# ORIG  +        self._add_text(t)
# T1'   +        self._add_text(var_1)
# ORIG           return t
# T1'            return var_1
# ORIG  +    fig, (ax1, ax2) = plt.subplots(1, 2)
# T1'   +    var_1, (val_1, item_1) = plt.subplots(1, 2)
# ORIG  +    assert not ax1.stale
# T1'   +    assert not val_1.stale
# ORIG  +    assert not ax2.stale
# T1'   +    assert not item_1.stale
# ORIG  +    assert not fig.stale
# T1'   +    assert not var_1.stale
# ORIG  +    txt1 = ax1.text(.5, .5, 'aardvark')
# T1'   +    elem_1 = val_1.text(.5, .5, 'aardvark')
# ORIG  +    assert ax1.stale
# T1'   +    assert val_1.stale
# ORIG  +    assert txt1.stale
# T1'   +    assert elem_1.stale
# ORIG  +    assert fig.stale
# T1'   +    assert var_1.stale
# ORIG  +    ann1 = ax2.annotate('aardvark', xy=[.5, .5])
# T1'   +    node_1 = item_1.annotate('aardvark', xy=[.5, .5])
# ORIG  +    assert ax2.stale
# T1'   +    assert item_1.stale
# ORIG  +    assert ann1.stale
# T1'   +    assert node_1.stale
# ORIG  +    assert fig.stale
# T1'   +    assert var_1.stale
# ORIG  +    assert not ax1.stale
# T1'   +    assert not val_1.stale
# ORIG  +    assert not ax2.stale
# T1'   +    assert not item_1.stale
# ORIG  +    assert not fig.stale
# T1'   +    assert not var_1.stale
```

## 16. pydata__xarray-3576

Renames visible in diff: `ds`→`var_1`

```diff
# ORIG           ds = self._to_temp_dataset().quantile(
# T1'            var_1 = self._to_temp_dataset().quantile(
```

## 17. sympy__sympy-17357

Renames visible in diff: `cos_in_csc_form`→`val_1`, `cos_in_csc_form`→`var_1`, `cos_in_sec_form`→`val_1`, `cos_in_sec_form`→`var_1`, `sin_in_csc_form`→`val_1`, `sin_in_csc_form`→`var_1`, `sin_in_sec_form`→`val_1`, `sin_in_sec_form`→`var_1`

```diff
# ORIG  -        sin_in_sec_form = sin(arg)._eval_rewrite_as_sec(arg)
# T1'   -        var_1 = sin(arg)._eval_rewrite_as_sec(arg)
# ORIG  -        cos_in_sec_form = cos(arg)._eval_rewrite_as_sec(arg)
# T1'   -        val_1 = cos(arg)._eval_rewrite_as_sec(arg)
# ORIG  +        sin_in_sec_form = sin(arg).rewrite(sec)
# T1'   +        var_1 = sin(arg).rewrite(sec)
# ORIG  +        cos_in_sec_form = cos(arg).rewrite(sec)
# T1'   +        val_1 = cos(arg).rewrite(sec)
# ORIG           return sin_in_sec_form / cos_in_sec_form
# T1'            return var_1 / val_1
# ORIG  -        sin_in_csc_form = sin(arg)._eval_rewrite_as_csc(arg)
# T1'   -        var_1 = sin(arg)._eval_rewrite_as_csc(arg)
# ORIG  -        cos_in_csc_form = cos(arg)._eval_rewrite_as_csc(arg)
# T1'   -        val_1 = cos(arg)._eval_rewrite_as_csc(arg)
# ORIG  +        sin_in_csc_form = sin(arg).rewrite(csc)
# T1'   +        var_1 = sin(arg).rewrite(csc)
# ORIG  +        cos_in_csc_form = cos(arg).rewrite(csc)
# T1'   +        val_1 = cos(arg).rewrite(csc)
# ORIG           return sin_in_csc_form / cos_in_csc_form
# T1'            return var_1 / val_1
# ORIG  -        cos_in_sec_form = cos(arg)._eval_rewrite_as_sec(arg)
# T1'   -        var_1 = cos(arg)._eval_rewrite_as_sec(arg)
# ORIG  -        sin_in_sec_form = sin(arg)._eval_rewrite_as_sec(arg)
# T1'   -        val_1 = sin(arg)._eval_rewrite_as_sec(arg)
# ORIG  +        cos_in_sec_form = cos(arg).rewrite(sec)
# T1'   +        var_1 = cos(arg).rewrite(sec)
# ORIG  +        sin_in_sec_form = sin(arg).rewrite(sec)
# T1'   +        val_1 = sin(arg).rewrite(sec)
# ORIG           return cos_in_sec_form / sin_in_sec_form
# T1'            return var_1 / val_1
# ORIG  -        cos_in_csc_form = cos(arg)._eval_rewrite_as_csc(arg)
# T1'   -        var_1 = cos(arg)._eval_rewrite_as_csc(arg)
# ORIG  -        sin_in_csc_form = sin(arg)._eval_rewrite_as_csc(arg)
# T1'   -        val_1 = sin(arg)._eval_rewrite_as_csc(arg)
# ORIG  +        cos_in_csc_form = cos(arg).rewrite(csc)
# T1'   +        var_1 = cos(arg).rewrite(csc)
# ORIG  +        sin_in_csc_form = sin(arg).rewrite(csc)
# T1'   +        val_1 = sin(arg).rewrite(csc)
# ORIG           return cos_in_csc_form / sin_in_csc_form
# T1'            return var_1 / val_1
```

## 18. sympy__sympy-10763

Renames visible in diff: `eq`→`node_1`, `eq`→`var_1`, `s`→`val_1`

```diff
# ORIG       eq = abs(1/(x - 1)) - 1 > 0
# T1'        var_1 = abs(1/(x - 1)) - 1 > 0
# ORIG       assert solveset_complex(s, x) == \
# T1'        assert solveset_complex(val_1, x) == \
# ORIG           FiniteSet(*Poly(s*4, domain='ZZ').all_roots())
# T1'            FiniteSet(*Poly(val_1*4, domain='ZZ').all_roots())
# ORIG       eq = x*(x - 1)**2*(x + 1)*(x**6 - x + 1)
# T1'        node_1 = x*(x - 1)**2*(x + 1)*(x**6 - x + 1)
# ORIG  -    assert list(solveset_complex(eq, x)) == \
# T1'   -    assert list(solveset_complex(node_1, x)) == \
# ORIG  +    assert solveset_complex(eq, x) == \
# T1'   +    assert solveset_complex(node_1, x) == \
```

## 19. pydata__xarray-10006

Renames visible in diff: `dtype_`→`var_1`, `lhs`→`entry_1`, `x`→`item_1`

```diff
# ORIG           lhs = np.vander(x, order)
# T1'            entry_1 = np.vander(item_1, order)
# ORIG  -            rcond = x.shape[0] * np.finfo(x.dtype).eps  # type: ignore[assignment]
# T1'   -            rcond = item_1.shape[0] * np.finfo(item_1.dtype).eps  # type: ignore[assignment]
# ORIG  +            rcond = x.shape[0] * np.finfo(x.dtype).eps
# T1'   +            rcond = item_1.shape[0] * np.finfo(item_1.dtype).eps
# ORIG       dtype_: np.typing.DTypeLike
# T1'        var_1: np.typing.DTypeLike
# ORIG           dtype_ = object
# T1'            var_1 = object
```

## 20. sympy__sympy-11997

Renames visible in diff: `M`→`cur_1`, `ax`→`var_1`, `ay`→`val_1`, `bx`→`item_1`, `by`→`elem_1`, `cx`→`node_1`, `cy`→`entry_1`, `dx`→`token_1`, `dy`→`temp_1`, `ex`→`buf_1`, `ey`→`obj_1`, `t0`→`ptr_1`, `t1`→`idx_1`

```diff
# ORIG  +    ax, ay, bx, by, cx, cy, dx, dy, ex, ey, t0, t1 = \
# T1'   +    var_1, val_1, item_1, elem_1, node_1, entry_1, token_1, temp_1, buf_1, obj_1, ptr_1, idx_1 = \
# ORIG  +    M = Matrix([[ax, ay, ax*t0, ay*t0, 0],
# T1'   +    cur_1 = Matrix([[var_1, val_1, var_1*ptr_1, val_1*ptr_1, 0],
# ORIG  +                [bx, by, bx*t0, by*t0, 0],
# T1'   +                [item_1, elem_1, item_1*ptr_1, elem_1*ptr_1, 0],
# ORIG  +                [cx, cy, cx*t0, cy*t0, 1],
# T1'   +                [node_1, entry_1, node_1*ptr_1, entry_1*ptr_1, 1],
# ORIG  +                [dx, dy, dx*t0, dy*t0, 1],
# T1'   +                [token_1, temp_1, token_1*ptr_1, temp_1*ptr_1, 1],
# ORIG  +                [ex, ey, 2*ex*t1 - ex*t0, 2*ey*t1 - ey*t0, 0]])
# T1'   +                [buf_1, obj_1, 2*buf_1*idx_1 - buf_1*ptr_1, 2*obj_1*idx_1 - obj_1*ptr_1, 0]])
# ORIG  +    assert M.rank() == 4
# T1'   +    assert cur_1.rank() == 4
```

## Checklist

- [x] 1. scikit-learn__scikit-learn-15532
- [x] 2. sympy__sympy-20018
- [x] 3. sympy__sympy-17786
- [x] 4. scikit-learn__scikit-learn-20580
- [x] 5. astropy__astropy-444
- [x] 6. scikit-learn__scikit-learn-29916
- [x] 7. sympy__sympy-21583
- [x] 8. sympy__sympy-23162
- [x] 9. sympy__sympy-26984
- [x] 10. matplotlib__matplotlib-3985
- [x] 11. pydata__xarray-3515
- [x] 12. sympy__sympy-17413
- [x] 13. matplotlib__matplotlib-8737
- [x] 14. astropy__astropy-1810
- [x] 15. matplotlib__matplotlib-5486
- [x] 16. pydata__xarray-3576
- [x] 17. sympy__sympy-17357
- [x] 18. sympy__sympy-10763
- [x] 19. pydata__xarray-10006
- [x] 20. sympy__sympy-11997

Reviewed by the researcher on 2026-11-26: all 20 sampled PRs judged OK (recorded in DEV-010; checklist ticked on 2026-12-01 to match).
